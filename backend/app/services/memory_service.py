import uuid
import logging
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage
from app.config import settings
from app.database import get_pool
from app.prompts import get_fact_extraction_prompt

logger = logging.getLogger("memory_service")

class ExtractedFact(BaseModel):
    category: str = Field(
        description=(
            "A concise, lowercase category name (e.g., 'preference', 'constraint', "
            "'decision', 'project', 'user_profile'). Reuse standard categories whenever "
            "possible. Only create a new category if the information absolutely does not fit."
        )
    )
    key: str = Field(
        description=(
            "Unique snake_case identifier for this specific fact (e.g., 'frontend_framework', "
            "'db_choice', 'user_role'). If the user updates or changes their mind, use the "
            "EXACT same key so the old fact gets overwritten."
        )
    )
    value: str = Field(
        description="A clear, concise 1-sentence statement of the fact, decision, or preference."
    )

class MemoryExtractionResult(BaseModel):
    facts: List[ExtractedFact] = Field(
        default_factory=list,
        description="List of newly established or updated facts from the conversation."
    )

# Fact extraction prompt loaded from Jinja2 templates (app/prompts/templates/fact_extraction.j2)
FACT_EXTRACTION_PROMPT = get_fact_extraction_prompt()

# Low-temperature Gemini model for deterministic structured extraction
_extraction_llm = ChatGoogleGenerativeAI(
    model=settings.GEMINI_MODEL,
    temperature=0.1,
    api_key=settings.GOOGLE_API_KEY,
)
_structured_extractor = _extraction_llm.with_structured_output(MemoryExtractionResult)

async def extract_facts_from_turn(user_message: str, assistant_reply: str) -> List[ExtractedFact]:
    """
    Analyzes the latest user/assistant exchange to extract structured facts, constraints, and preferences.
    """
    if not user_message.strip():
        return []

    input_text = f"User: {user_message.strip()}\n\nAssistant: {assistant_reply.strip()}"
    try:
        messages = [
            SystemMessage(content=get_fact_extraction_prompt()),
            HumanMessage(content=input_text)
        ]
        result: MemoryExtractionResult = await _structured_extractor.ainvoke(messages)
        return result.facts if result and result.facts else []
    except Exception as exc:
        logger.error(f"Error during structured fact extraction: {exc}")
        return []

async def upsert_facts(conv_id: str, facts: List[ExtractedFact]):
    """
    Saves or updates extracted facts in PostgreSQL for the given conversation.
    """
    if not facts:
        return

    pool = get_pool()
    async with pool.connection() as conn:
        # Ensure conversation record exists to satisfy foreign key constraint
        await conn.execute(
            """
            INSERT INTO conversations (id, title, updated_at)
            VALUES (%s, 'New Thread', NOW())
            ON CONFLICT (id) DO UPDATE SET updated_at = NOW();
            """,
            (conv_id,)
        )

        for fact in facts:
            clean_category = fact.category.strip().lower().replace(" ", "_")
            clean_key = fact.key.strip().lower().replace(" ", "_")
            clean_value = fact.value.strip()

            if not clean_key or not clean_value:
                continue

            fact_id = f"fact_{uuid.uuid4().hex[:12]}"
            await conn.execute(
                """
                INSERT INTO structured_memories (id, conversation_id, category, key, value, updated_at)
                VALUES (%s, %s, %s, %s, %s, NOW())
                ON CONFLICT (conversation_id, key) DO UPDATE
                SET category = EXCLUDED.category,
                    value = EXCLUDED.value,
                    updated_at = NOW();
                """,
                (fact_id, conv_id, clean_category, clean_key, clean_value)
            )

async def get_active_facts(conv_id: str) -> List[Dict[str, Any]]:
    """
    Retrieves all active structured facts for the conversation.
    """
    pool = get_pool()
    async with pool.connection() as conn:
        cursor = await conn.execute(
            """
            SELECT id, conversation_id, category, key, value, created_at, updated_at
            FROM structured_memories
            WHERE conversation_id = %s
            ORDER BY created_at ASC;
            """,
            (conv_id,)
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

async def delete_fact(conv_id: str, key: str) -> bool:
    """
    Removes a structured fact if explicitly deleted.
    """
    pool = get_pool()
    async with pool.connection() as conn:
        cursor = await conn.execute(
            """
            DELETE FROM structured_memories
            WHERE conversation_id = %s AND key = %s;
            """,
            (conv_id, key)
        )
        return cursor.rowcount > 0
