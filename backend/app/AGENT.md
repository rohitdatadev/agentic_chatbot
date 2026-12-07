# backend/app Context

Detailed implementation context for the core backend package.

## Configuration & Database

- `config.py` (`Settings`):
  - LLM & Embeddings: `LLM_PROVIDER` (`google` or `portkey`), `GEMINI_MODEL` (`gemini-2.5-flash`), `PORTKEY_PROVIDER` (`@vertexai-aifoundry-global-001`), `PORTKEY_MODEL` (`gemini-3.5-flash`), `PORTKEY_BASE_URL` (`https://portkey.syngenta.com/v1`), `EMBEDDING_MODEL` (`gemini-embedding-001`, 768-dim), `TEMPERATURE` (`0.7`).
  - Memory thresholds: `ENABLE_EMBEDDING_MEMORY` (`false` by default; toggles background embedding generation and pgvector historical retrieval), `SUMMARIZE_THRESHOLD` (`10`), `RECENT_MESSAGES_WINDOW` (`6`), `SIMILARITY_THRESHOLD` (`0.65`), `MAX_RETRIEVED_HISTORICAL_MESSAGES` (`3`).
  - PII settings: `ENABLE_PII_MASKING` (`true`), `PII_SCORE_THRESHOLD` (`0.40`), `PII_GLINER_MODEL` (`fastino/gliner2-privacy-filter-PII-multi`).
  - Browser & Workspace settings: `BROWSER_PROFILE_DIR` (`backend/.browser_profile`), `BROWSER_HEADLESS` (`false`), `BROWSER_MAX_STEPS` (`25`), `WORKSPACE_ROOT` (`workspace/`), `ENABLE_SANDBOX_EXEC` (`true` on macOS).
- `database.py`:
  - Async `psycopg_pool` (`get_pool()`, `init_db()`, `close_db()`).
  - Manages PostgreSQL tables, `pgvector` extension, `pii_vault`, and LangGraph checkpointer.

## Request & Graph Flow

1. **Routes (`routes/`):**
   - `chat_router.py` — Handles chat requests via shared `stream_graph_execution()`: masks prompts via `pii_service.anonymize_text()`, emits `tool_status` and `approval_required` SSE events, deanonymizes chunks via `pii_stream.StreamingDeanonymizer`, and schedules background memory/summary/titling updates.
   - `approvals_router.py` — `POST /api/approvals` resumes paused LangGraph `interrupt()` executions via `Command(resume={"approved": ...})`.
   - `integrations_router.py` — `/api/integrations` endpoints for listing approved MCP extensions, installing (with connection test), toggling, and uninstalling.
   - `conversations_router.py` — CRUD endpoints for listing, loading (with deanonymization), renaming, and deleting conversations.
2. **Agent (`agent/`):**
   - `state.py` (`ChatState`), `nodes.py` (`chatbot_node` with `MAX_TOOL_ROUNDS_PER_TURN = 3` and flattened synthesis for Portkey/VertexAI), `graph.py` (`build_graph` with `ToolNode` + `tools_condition`), `prompts.py`.
3. **Security (`security/`):**
   - `permissions.py` — `resolve_safe_path()` (symlink-safe `WORKSPACE_ROOT` jailing + `.env`/`.git`/`.browser_profile`/key deny-list), `validate_command()` (`shell=False` allowlist), `build_sandboxed_args()` (macOS `sandbox-exec`).
   - `approval.py` — `require_approval()` using LangGraph `interrupt()`.
   - `audit.py` — `audit_log()` structured security logging.
4. **Tools (`tools/`):**
   - `registry.py` — Central `get_tools()` registry.
   - `native/pii.py` — Shared `deanonymize_text()` / `resolve_tool_text()` helper.
   - `native/web_search.py` — Zero-key search & fetch: `google_news_search`, `web_search`, `fetch_webpage`.
   - `native/filesystem.py` — Auto-allowed read tools (`list_dir`, `read_file`, `search_files`) and HITL-approved mutating/command tools (`write_file`, `edit_file`, `run_command`).
   - `browser/browser_tools.py` — Persistent-profile Chromium automation: `run_browser_task` and `open_browser_for_login`.
5. **Integrations (`integrations/mcp/`):**
   - `catalog.json` & `catalog.py` — Curated, backend-controlled `ExtensionManifest` catalog (`github`, `context7`, `sequential-thinking`, `memory-graph`).
   - `manager.py` — `MCPManager` (`MultiServerMCPClient`), loads enabled extensions from `installed_extensions`, wraps `approval_required_tools` with `require_approval()`, and feeds `registry.get_tools()`.
6. **Memory (`memory/`):**
   - `context_assembler.py`, `memory_service.py`, `summary_service.py`, `embedding_service.py`.
6. **Schemas (`models/schemas.py`) & Prompts (`prompts/`):**
   - Pydantic schemas and Jinja2 templates.

## Services (`services/`)

- **PII Protection:**
  - `pii_service.py` — Primary neural engine uses Fastino GLiNER2 (`threshold=0.40`) with `GLINER2_LABEL_MAP` (excludes noisy `employer`/`employment_status` from runtime chat masking). Augmented with syntactic regex/validation (`_URL_REGEX`, `ipaddress.IPv6Address`, `_SWIFT_VALID_REGEX`, `ApiKeyRecognizer`) and Presidio `_analyzer` fallback. Persists per-conversation placeholder mappings in `pii_vault`.
  - `pii_stream.py` (`StreamingDeanonymizer`) — Buffers partial `<ENTITY_N>` tags split across SSE chunks and restores original values in real time without stalling on math `<`/`>` operators.
- **LLM Factory:**
  - `llm_factory.py` — `get_chat_model()` and `get_portkey_client()` supporting `google` (`ChatGoogleGenerativeAI`) and `portkey` (`ChatOpenAI` with `createHeaders` provider/virtual-key headers).
- **4-Tier Hybrid Memory:**
  - `context_assembler.py` — Combines system prompt, recent sliding window, running summary, structured facts, and (when `ENABLE_EMBEDDING_MEMORY` is `true`) semantic retrieval within token budgets.
  - `conversation_service.py` — Persists turns and loads/deanonymizes conversation history.
  - `memory_service.py` — Extracts and upserts structured key-value facts (`snake_case`, contradiction overwrite).
  - `summary_service.py` — Maintains rolling conversation summaries once turn count crosses `SUMMARIZE_THRESHOLD`.
  - `embedding_service.py` — Generates 768-dim `gemini-embedding-001` vectors for episodic pgvector similarity search.
  - `titling_service.py` — Generates concise conversation titles.
