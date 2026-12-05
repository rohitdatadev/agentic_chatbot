import logging
from typing import List, Dict, Any, Tuple
import tiktoken
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage, BaseMessage
from app.config import settings
from app.database import get_pool
from app.memory import memory_service, embedding_service
from app.prompts import get_system_prompt

logger = logging.getLogger("context_assembler")

# Token budgeting limits
BUDGET_FACTS = 500
BUDGET_SUMMARY = 700
BUDGET_RETRIEVED = 900

try:
    _tokenizer = tiktoken.get_encoding("cl100k_base")
except Exception:
    _tokenizer = None

def count_tokens(text: str) -> int:
    """Estimates token count using tiktoken or character fallback."""
    if not text:
        return 0
    if _tokenizer:
        return len(_tokenizer.encode(text))
    return len(text) // 4

async def fetch_recent_messages(conv_id: str, limit: int) -> List[Dict[str, Any]]:
    """Fetches the latest N messages in chronological order."""
    pool = get_pool()
    async with pool.connection() as conn:
        cursor = await conn.execute(
            """
            SELECT id, role, content, created_at
            FROM (
                SELECT id, role, content, created_at
                FROM messages
                WHERE conversation_id = %s
                ORDER BY created_at DESC
                LIMIT %s
            ) sub
            ORDER BY created_at ASC;
            """,
            (conv_id, limit)
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]

async def fetch_conversation_summary(conv_id: str) -> str:
    """Fetches existing summary for a conversation."""
    pool = get_pool()
    async with pool.connection() as conn:
        cursor = await conn.execute(
            "SELECT summary FROM conversations WHERE id = %s;",
            (conv_id,)
        )
        row = await cursor.fetchone()
        return (row["summary"] if row and row["summary"] else "").strip()

async def assemble_context(conv_id: str, current_user_query: str) -> List[BaseMessage]:
    """
    Constructs the complete, token-budgeted context for the LLM.
    Combines:
      1. Base System Prompt
      2. Structured Facts (preferences, constraints, decisions)
      3. Rolling Conversation Summary
      4. Retrieved Historical Turns (via pgvector semantic search)
      5. Recent Messages (verbatim sliding window)
    """
    # 1. Fetch memory tiers in parallel
    facts = await memory_service.get_active_facts(conv_id)
    summary = await fetch_conversation_summary(conv_id)
    recent_db_messages = await fetch_recent_messages(conv_id, settings.RECENT_MESSAGES_WINDOW)

    # 2. Vector search for older relevant turns outside the recent window
    retrieved_turns = []
    if settings.ENABLE_EMBEDDING_MEMORY and current_user_query.strip():
        retrieved_turns = await embedding_service.search_relevant_historical_messages(
            conv_id=conv_id,
            query=current_user_query,
            limit=settings.MAX_RETRIEVED_HISTORICAL_MESSAGES,
            exclude_recent_count=settings.RECENT_MESSAGES_WINDOW
        )

    # 3. Assemble System Context with Budget Constraints via Jinja2 Template
    budgeted_facts = []
    if facts:
        fact_tokens = 0
        for f in facts:
            line = f"- [{f['category'].upper()}] {f['key']}: {f['value']}"
            t_count = count_tokens(line)
            if fact_tokens + t_count > BUDGET_FACTS:
                break
            budgeted_facts.append(f)
            fact_tokens += t_count

    budgeted_retrieved = []
    if retrieved_turns:
        history_tokens = 0
        for turn in retrieved_turns:
            line = f"[{turn['role'].capitalize()}]: {turn['content']}"
            t_count = count_tokens(line)
            if history_tokens + t_count > BUDGET_RETRIEVED:
                break
            budgeted_retrieved.append(turn)
            history_tokens += t_count

    system_prompt_content = get_system_prompt(
        facts=budgeted_facts,
        summary=summary,
        retrieved_turns=budgeted_retrieved
    )
    assembled_system_message = SystemMessage(content=system_prompt_content)

    # 4. Convert recent messages to LangChain messages
    context_messages: List[BaseMessage] = [assembled_system_message]
    for m in recent_db_messages:
        if m["role"] == "user":
            context_messages.append(HumanMessage(content=m["content"]))
        elif m["role"] == "assistant":
            context_messages.append(AIMessage(content=m["content"]))

    # If the current prompt is not yet in the DB recent messages (optimistic handling),
    # ensure the latest query is at the tail
    if not recent_db_messages or recent_db_messages[-1]["content"] != current_user_query:
        context_messages.append(HumanMessage(content=current_user_query))

    return context_messages
