import asyncio
from typing import Optional
from psycopg_pool import AsyncConnectionPool
from psycopg.rows import dict_row
from pgvector.psycopg import register_vector_async
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from app.config import settings

pool: Optional[AsyncConnectionPool] = None
checkpointer: Optional[AsyncPostgresSaver] = None

CREATE_TABLES_SQL = """
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS conversations (
    id VARCHAR(255) PRIMARY KEY,
    title VARCHAR(255) NOT NULL DEFAULT 'New Thread',
    summary TEXT DEFAULT '',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS messages (
    id VARCHAR(255) PRIMARY KEY,
    conversation_id VARCHAR(255) NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role VARCHAR(50) NOT NULL,
    content TEXT NOT NULL,
    latency VARCHAR(50),
    embedding vector(768),
    token_count INT DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_messages_conversation_id ON messages(conversation_id);
CREATE INDEX IF NOT EXISTS idx_conversations_updated_at ON conversations(updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_messages_embedding ON messages USING hnsw (embedding vector_cosine_ops);

CREATE TABLE IF NOT EXISTS structured_memories (
    id VARCHAR(255) PRIMARY KEY,
    conversation_id VARCHAR(255) NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    category VARCHAR(100) NOT NULL,
    key VARCHAR(100) NOT NULL,
    value TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    CONSTRAINT uq_conv_key UNIQUE (conversation_id, key)
);

CREATE INDEX IF NOT EXISTS idx_memories_conv_id ON structured_memories(conversation_id);
CREATE INDEX IF NOT EXISTS idx_memories_category ON structured_memories(category);

CREATE TABLE IF NOT EXISTS pii_vault (
    id VARCHAR(255) PRIMARY KEY,
    conversation_id VARCHAR(255) NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    placeholder VARCHAR(100) NOT NULL,
    original_value TEXT NOT NULL,
    entity_type VARCHAR(100) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    CONSTRAINT uq_conv_placeholder UNIQUE (conversation_id, placeholder),
    CONSTRAINT uq_conv_original UNIQUE (conversation_id, original_value)
);

CREATE INDEX IF NOT EXISTS idx_pii_vault_conv ON pii_vault(conversation_id);

CREATE TABLE IF NOT EXISTS installed_extensions (
    extension_id VARCHAR(120) PRIMARY KEY,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    env_config JSONB NOT NULL DEFAULT '{}'::jsonb,
    installed_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);
"""

async def _configure_connection(conn):
    await register_vector_async(conn)

async def init_db():
    global pool, checkpointer
    
    # Initialize PostgreSQL connection pool with pgvector handler, autocommit, and dict_row
    pool = AsyncConnectionPool(
        conninfo=settings.DATABASE_URL,
        max_size=20,
        open=False,
        configure=_configure_connection,
        kwargs={"autocommit": True, "row_factory": dict_row}
    )
    await pool.open()

    # 1. Create Application relational tables & pgvector structures
    async with pool.connection() as conn:
        await conn.execute(CREATE_TABLES_SQL)

    # 2. Setup LangGraph checkpoint tables (checkpoints, checkpoint_blobs, checkpoint_writes)
    checkpointer = AsyncPostgresSaver(pool)
    await checkpointer.setup()

async def close_db():
    global pool
    if pool is not None:
        await pool.close()

def get_checkpointer() -> AsyncPostgresSaver:
    if checkpointer is None:
        raise RuntimeError("Database checkpointer not initialized. Call init_db() first.")
    return checkpointer

def get_pool() -> AsyncConnectionPool:
    if pool is None:
        raise RuntimeError("Database pool not initialized. Call init_db() first.")
    return pool
