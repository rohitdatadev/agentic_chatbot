from app.agent import graph
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.database import init_db, close_db
from app.integrations.mcp.manager import mcp_manager
from app.routes import approvals_router, chat_router, conversations_router, integrations_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("main")

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manages startup and shutdown lifecycles:
    - Connects connection pool to PostgreSQL + pgvector
    - Sets up relational tables and LangGraph checkpointer
    - Closes connection pool gracefully on shutdown
    """
    logger.info("Initializing PostgreSQL pool and Hybrid Memory tables...")
    await init_db()
    logger.info("Database and checkpointer initialized successfully.")
    try:
        await mcp_manager.refresh()
        logger.info("MCP extensions initialized (%d active tools).", len(mcp_manager.get_active_tools()))
    except Exception as exc:
        logger.warning("Failed to initialize MCP extensions on startup: %s", exc)
    yield
    logger.info("Shutting down MCP extensions and database connections...")
    await mcp_manager.shutdown()
    await close_db()
    logger.info("Application shutdown complete.")

app = FastAPI(
    title="Hybrid Memory LangGraph Chatbot API",
    description="Fullstack chatbot with 4-tier Hybrid Memory (pgvector, structured facts, summary, sliding window).",
    version="2.0.0",
    lifespan=lifespan
)

# Enable CORS for React frontend (Vite dev server)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount modular routers
app.include_router(chat_router.router)
app.include_router(conversations_router.router)
app.include_router(approvals_router.router)
app.include_router(integrations_router.router)

@app.get("/health")
async def health_check():
    return {
        "status": "ok",
        "service": "Hybrid Memory LangGraph Gemini Backend",
        "model": settings.GEMINI_MODEL,
        "embedding_model": settings.EMBEDDING_MODEL,
        "pii_masking_enabled": settings.ENABLE_PII_MASKING,
        "memory_tiers": [
            "recent_messages_window",
            "conversation_summary",
            "structured_memories",
            "episodic_pgvector_search"
        ]
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)