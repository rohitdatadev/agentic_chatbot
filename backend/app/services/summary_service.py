import logging
from typing import Optional
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage
from app.config import settings
from app.database import get_pool
from app.prompts import get_summary_system_prompt, get_summary_user_prompt

logger = logging.getLogger("summary_service")

# Summary prompt loaded from Jinja2 templates (app/prompts/templates/summary_system.j2)
SUMMARY_SYSTEM_PROMPT = get_summary_system_prompt()

_summarizer_llm = ChatGoogleGenerativeAI(
    model=settings.GEMINI_MODEL,
    temperature=0.2,
    api_key=settings.GOOGLE_API_KEY,
)

async def maybe_update_summary(conv_id: str) -> Optional[str]:
    """
    Checks if a conversation exceeds the summarization threshold (e.g. 10 messages).
    If so, compresses older messages that rolled out of the recent window into an updated summary.
    """
    pool = get_pool()
    async with pool.connection() as conn:
        # 1. Check message count and existing summary
        c_cur = await conn.execute(
            "SELECT summary FROM conversations WHERE id = %s;",
            (conv_id,)
        )
        c_row = await c_cur.fetchone()
        existing_summary = c_row["summary"] if c_row and c_row["summary"] else ""

        count_cur = await conn.execute(
            "SELECT COUNT(*)::int AS count FROM messages WHERE conversation_id = %s;",
            (conv_id,)
        )
        count_row = await count_cur.fetchone()
        total_messages = count_row["count"] if count_row else 0

        # Only summarize if message count reaches threshold
        if total_messages < settings.SUMMARIZE_THRESHOLD:
            return existing_summary

        # 2. Fetch older messages that rolled out of the recent window
        # (Exclude the latest RECENT_MESSAGES_WINDOW messages)
        older_cur = await conn.execute(
            """
            SELECT role, content
            FROM messages
            WHERE conversation_id = %s
              AND id NOT IN (
                  SELECT id FROM messages
                  WHERE conversation_id = %s
                  ORDER BY created_at DESC
                  LIMIT %s
              )
            ORDER BY created_at ASC;
            """,
            (conv_id, conv_id, settings.RECENT_MESSAGES_WINDOW)
        )
        older_rows = await older_cur.fetchall()
        if not older_rows:
            return existing_summary

        older_text = "\n".join([f"{r['role'].capitalize()}: {r['content']}" for r in older_rows])

        # 3. Call LLM to produce updated summary via Jinja2 prompt template
        content_prompt = get_summary_user_prompt(
            older_text=older_text,
            existing_summary=existing_summary
        )

        try:
            response = await _summarizer_llm.ainvoke([
                SystemMessage(content=SUMMARY_SYSTEM_PROMPT),
                HumanMessage(content=content_prompt)
            ])
            updated_summary = response.content.strip()

            # 4. Save updated summary to database
            await conn.execute(
                """
                UPDATE conversations
                SET summary = %s, updated_at = NOW()
                WHERE id = %s;
                """,
                (updated_summary, conv_id)
            )
            return updated_summary
        except Exception as exc:
            logger.error(f"Failed to update summary for thread {conv_id}: {exc}")
            return existing_summary
