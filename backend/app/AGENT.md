# backend/app Context

Detailed implementation context for the core backend package.

## Configuration & Database

- `config.py` (`Settings`):
  - LLM & Embeddings: `GEMINI_MODEL` (`gemini-2.5-flash`), `EMBEDDING_MODEL` (`gemini-embedding-001`, 768-dim), `TEMPERATURE` (`0.7`).
  - Memory thresholds: `SUMMARIZE_THRESHOLD` (`10`), `RECENT_MESSAGES_WINDOW` (`6`), `SIMILARITY_THRESHOLD` (`0.65`), `MAX_RETRIEVED_HISTORICAL_MESSAGES` (`3`).
  - PII settings: `ENABLE_PII_MASKING` (`true`), `PII_SCORE_THRESHOLD` (`0.40`), `PII_GLINER_MODEL` (`fastino/gliner2-privacy-filter-PII-multi`).
- `database.py`:
  - Async `psycopg_pool` (`get_pool()`, `init_db()`, `close_db()`).
  - Manages PostgreSQL tables, `pgvector` extension, `pii_vault`, and LangGraph checkpointer.

## Request & Graph Flow

1. **Routes (`routes/`):**
   - `chat_router.py` — Handles chat requests: masks incoming user prompts via `pii_service.anonymize_text()`, invokes LangGraph streaming, deanonymizes streamed chunks via `pii_stream.StreamingDeanonymizer`, and schedules background memory/summary/titling updates.
   - `conversations_router.py` — CRUD endpoints for listing, loading (with deanonymization), renaming, and deleting conversations.
2. **Graph (`graph/workflow.py`):**
   - LangGraph workflow orchestrating context assembly and Gemini model streaming.
3. **Schemas (`models/schemas.py`):**
   - Pydantic request/response and structured memory extraction schemas.
4. **Prompts (`prompts/`):**
   - `engine.py` + Jinja2 `templates/` for system prompt rendering, memory extraction, summarization, and titling.

## Services (`services/`)

- **PII Protection:**
  - `pii_service.py` — Primary neural engine uses Fastino GLiNER2 (`threshold=0.40`) with `GLINER2_LABEL_MAP` (excludes noisy `employer`/`employment_status` from runtime chat masking). Augmented with syntactic regex/validation (`_URL_REGEX`, `ipaddress.IPv6Address`, `_SWIFT_VALID_REGEX`, `ApiKeyRecognizer`) and Presidio `_analyzer` fallback. Persists per-conversation placeholder mappings in `pii_vault`.
  - `pii_stream.py` (`StreamingDeanonymizer`) — Buffers partial `<ENTITY_N>` tags split across SSE chunks and restores original values in real time without stalling on math `<`/`>` operators.
- **4-Tier Hybrid Memory:**
  - `context_assembler.py` — Combines system prompt, recent sliding window, running summary, structured facts, and semantic retrieval within token budgets.
  - `conversation_service.py` — Persists turns and loads/deanonymizes conversation history.
  - `memory_service.py` — Extracts and upserts structured key-value facts (`snake_case`, contradiction overwrite).
  - `summary_service.py` — Maintains rolling conversation summaries once turn count crosses `SUMMARIZE_THRESHOLD`.
  - `embedding_service.py` — Generates 768-dim `gemini-embedding-001` vectors for episodic pgvector similarity search.
  - `titling_service.py` — Generates concise conversation titles.
