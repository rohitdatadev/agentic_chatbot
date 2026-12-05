import logging
from typing import List, Optional, Dict, Any
from google import genai
from app.config import settings
from app.database import get_pool

logger = logging.getLogger("embedding_service")

# Initialize Google GenAI client
client = genai.Client(api_key=settings.GOOGLE_API_KEY)

async def generate_embedding(text: str) -> Optional[List[float]]:
    """
    Generates a 768-dimensional embedding vector for the given text using Gemini Embeddings.
    """
    cleaned_text = text.strip()
    if not cleaned_text:
        return None

    try:
        response = await client.aio.models.embed_content(
            model=settings.EMBEDDING_MODEL,
            contents=cleaned_text,
            config={"output_dimensionality": settings.EMBEDDING_DIMENSION}
        )
        if response and response.embeddings:
            return response.embeddings[0].values
    except Exception as exc:
        logger.error(f"Failed to generate embedding: {exc}")
    return None

async def save_message_embedding(message_id: str, embedding: List[float]):
    """
    Persists an embedding vector to a message record in PostgreSQL.
    """
    if not embedding:
        return

    pool = get_pool()
    async with pool.connection() as conn:
        await conn.execute(
            """
            UPDATE messages
            SET embedding = %s
            WHERE id = %s;
            """,
            (embedding, message_id)
        )

async def search_relevant_historical_messages(
    conv_id: str,
    query: str,
    limit: Optional[int] = None,
    exclude_recent_count: Optional[int] = None
) -> List[Dict[str, Any]]:
    """
    Searches for messages in the conversation that are semantically relevant to the query,
    excluding the most recent N messages that are already in the sliding window.
    """
    limit = limit if limit is not None else settings.MAX_RETRIEVED_HISTORICAL_MESSAGES
    exclude_count = exclude_recent_count if exclude_recent_count is not None else settings.RECENT_MESSAGES_WINDOW

    query_vector = await generate_embedding(query)
    if not query_vector:
        return []

    pool = get_pool()
    async with pool.connection() as conn:
        if exclude_count > 0:
            query_sql = """
            SELECT 
                id, 
                role, 
                content, 
                created_at,
                (1 - (embedding <=> %s::vector)) AS similarity
            FROM messages
            WHERE conversation_id = %s
              AND embedding IS NOT NULL
              AND id NOT IN (
                  SELECT id FROM messages
                  WHERE conversation_id = %s
                  ORDER BY created_at DESC
                  LIMIT %s
              )
              AND (1 - (embedding <=> %s::vector)) >= %s
            ORDER BY similarity DESC
            LIMIT %s;
            """
            params = (
                query_vector,
                conv_id,
                conv_id,
                exclude_count,
                query_vector,
                settings.SIMILARITY_THRESHOLD,
                limit
            )
        else:
            query_sql = """
            SELECT 
                id, 
                role, 
                content, 
                created_at,
                (1 - (embedding <=> %s::vector)) AS similarity
            FROM messages
            WHERE conversation_id = %s
              AND embedding IS NOT NULL
              AND (1 - (embedding <=> %s::vector)) >= %s
            ORDER BY similarity DESC
            LIMIT %s;
            """
            params = (
                query_vector,
                conv_id,
                query_vector,
                settings.SIMILARITY_THRESHOLD,
                limit
            )

        cursor = await conn.execute(query_sql, params)
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]
