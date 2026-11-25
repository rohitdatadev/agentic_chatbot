import uuid
from typing import List, Optional
from datetime import datetime
from app.database import get_pool
from app.models.schemas import ConversationItem, ConversationDetail, MessageSchema

async def ensure_conversation(conv_id: str, title: str = "New Thread") -> str:
    pool = get_pool()
    async with pool.connection() as conn:
        await conn.execute(
            """
            INSERT INTO conversations (id, title, updated_at)
            VALUES (%s, %s, NOW())
            ON CONFLICT (id) DO UPDATE
            SET updated_at = NOW();
            """,
            (conv_id, title)
        )
    return conv_id

async def list_conversations() -> List[ConversationItem]:
    pool = get_pool()
    async with pool.connection() as conn:
        cursor = await conn.execute(
            """
            SELECT 
                c.id, 
                c.title, 
                c.summary,
                c.created_at, 
                c.updated_at,
                COUNT(m.id)::int as message_count
            FROM conversations c
            LEFT JOIN messages m ON c.id = m.conversation_id
            GROUP BY c.id
            ORDER BY c.updated_at DESC;
            """
        )
        rows = await cursor.fetchall()
        return [
            ConversationItem(
                id=r["id"],
                title=r["title"],
                summary=r["summary"] or "",
                created_at=r["created_at"],
                updated_at=r["updated_at"],
                message_count=r["message_count"]
            )
            for r in rows
        ]

async def get_conversation(conv_id: str) -> Optional[ConversationDetail]:
    pool = get_pool()
    async with pool.connection() as conn:
        c_cursor = await conn.execute(
            "SELECT id, title, summary, created_at, updated_at FROM conversations WHERE id = %s;",
            (conv_id,)
        )
        c_row = await c_cursor.fetchone()
        if not c_row:
            return None

        m_cursor = await conn.execute(
            """
            SELECT id, conversation_id, role, content, latency, created_at
            FROM messages
            WHERE conversation_id = %s
            ORDER BY created_at ASC;
            """,
            (conv_id,)
        )
        m_rows = await m_cursor.fetchall()

        # Deanonymize messages for user-facing presentation if vault mappings exist
        from app.services import pii_service
        vault_map = await pii_service.get_vault_mappings(conv_id)

        messages = []
        for row in m_rows:
            content = row["content"]
            if vault_map:
                content = pii_service.deanonymize_text(content, vault_map)
            messages.append(
                MessageSchema(
                    id=row["id"],
                    conversation_id=row["conversation_id"],
                    role=row["role"],
                    content=content,
                    latency=row["latency"],
                    created_at=row["created_at"]
                )
            )

        return ConversationDetail(
            id=c_row["id"],
            title=c_row["title"],
            summary=c_row["summary"] or "",
            created_at=c_row["created_at"],
            updated_at=c_row["updated_at"],
            messages=messages
        )

async def rename_conversation(conv_id: str, new_title: str) -> bool:
    pool = get_pool()
    async with pool.connection() as conn:
        cursor = await conn.execute(
            """
            UPDATE conversations
            SET title = %s, updated_at = NOW()
            WHERE id = %s;
            """,
            (new_title, conv_id)
        )
        return cursor.rowcount > 0

async def delete_conversation(conv_id: str) -> bool:
    pool = get_pool()
    async with pool.connection() as conn:
        # Delete app records (messages cascade automatically)
        cursor = await conn.execute("DELETE FROM conversations WHERE id = %s;", (conv_id,))
        # Also clean up LangGraph checkpoints for this thread
        await conn.execute("DELETE FROM checkpoints WHERE thread_id = %s;", (conv_id,))
        await conn.execute("DELETE FROM checkpoint_blobs WHERE thread_id = %s;", (conv_id,))
        await conn.execute("DELETE FROM checkpoint_writes WHERE thread_id = %s;", (conv_id,))
        return cursor.rowcount > 0

async def save_message(
    conv_id: str,
    role: str,
    content: str,
    msg_id: Optional[str] = None,
    latency: Optional[str] = None
) -> str:
    message_id = msg_id or ("msg_" + uuid.uuid4().hex[:12])
    pool = get_pool()
    async with pool.connection() as conn:
        # Ensure conversation exists
        await conn.execute(
            """
            INSERT INTO conversations (id, title, updated_at)
            VALUES (%s, 'New Thread', NOW())
            ON CONFLICT (id) DO UPDATE SET updated_at = NOW();
            """,
            (conv_id,)
        )
        # Insert message
        await conn.execute(
            """
            INSERT INTO messages (id, conversation_id, role, content, latency, created_at)
            VALUES (%s, %s, %s, %s, %s, NOW());
            """,
            (message_id, conv_id, role, content, latency)
        )
    return message_id

async def update_conversation_summary(conv_id: str, summary: str):
    pool = get_pool()
    async with pool.connection() as conn:
        await conn.execute(
            "UPDATE conversations SET summary = %s, updated_at = NOW() WHERE id = %s;",
            (summary, conv_id)
        )
