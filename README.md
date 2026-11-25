# Fullstack AI Chatbot (`rohitp`)

A fullstack AI chatbot built with **React 19 + Vite** (frontend) and **FastAPI + LangGraph + Gemini 2.5 Flash** (backend), featuring **4-tier hybrid memory** (PostgreSQL + `pgvector`) and **real-time PII masking and streaming deanonymization**.

---

## Features

- **4-Tier Hybrid Memory (`PostgreSQL` + `pgvector`):**
  1. **Recent Sliding Window:** Keeps the latest turns (`RECENT_MESSAGES_WINDOW = 6`) in immediate context.
  2. **Running Summary:** Automatically summarizes older turns once conversation length crosses `SUMMARIZE_THRESHOLD = 10`.
  3. **Structured Facts:** Extracts and upserts `snake_case` user/context facts with contradiction overwriting.
  4. **Episodic Semantic Retrieval:** Embeds messages using `gemini-embedding-001` (768-dim) and retrieves relevant historical turns via `pgvector` similarity search (`SIMILARITY_THRESHOLD = 0.65`).
- **Real-Time PII Protection:**
  - Masks sensitive entities in incoming prompts before they reach the LLM using **Fastino GLiNER2** (`fastino/gliner2-privacy-filter-PII-multi` @ `0.40`), augmented with syntactic regex/validators (URLs, IPv6, SWIFT, API keys) and a Presidio fallback.
  - Persists per-conversation placeholder mappings (`<ENTITY_N>`) in `pii_vault` and restores original values in real time during SSE streaming via `StreamingDeanonymizer`.
- **Live SSE Streaming & Auto-Titling:** Streams Gemini responses chunk-by-chunk over Server-Sent Events and generates concise conversation titles in the background.
- **Minimalist React 19 UI:** Conversation sidebar, markdown & syntax-styled code blocks with copy buttons, light/dark themes, settings modal, and an auto-expanding composer.

---

## Project Structure

```text
rohitp/
├── backend/                     # FastAPI + LangGraph + Gemini backend
│   ├── app/
│   │   ├── config.py            # Model, memory, and PII configuration
│   │   ├── database.py          # Async psycopg pool, pgvector, pii_vault, checkpointer
│   │   ├── graph/               # LangGraph workflow orchestration
│   │   ├── models/              # Pydantic schemas
│   │   ├── prompts/             # Jinja2 prompt engine & templates
│   │   ├── routes/              # Chat SSE & conversation CRUD endpoints
│   │   └── services/            # Memory, summary, embedding, titling, PII masking/streaming
│   ├── docs/                    # Architecture, memory, and run docs
│   ├── tests/                   # Pytest unit tests & PII evaluation/tuning benchmarks
│   ├── main.py                  # FastAPI entry point (/health, CORS, lifespan)
│   └── requirements.txt         # Python dependencies
├── frontend/                    # React 19 + Vite 8 chat UI
│   ├── src/
│   │   ├── App.jsx              # Root state, thread management, SSE client
│   │   └── components/          # Sidebar, Header, MessageList, MarkdownRenderer, Composer, SettingsModal
│   ├── index.html               # Entry HTML
│   ├── package.json             # Node dependencies & scripts
│   └── vite.config.js           # Vite configuration
└── venv/                        # Shared Python 3.13 virtual environment
```

---

## Prerequisites

- **Python 3.13** (with `venv/`)
- **Node.js & npm** (for `frontend/`)
- **PostgreSQL** with the **`pgvector`** extension enabled
- **Google Gemini API Key** (`GOOGLE_API_KEY` in `backend/.env`, along with `DATABASE_URL`)

---

## How to Run

### 1. Start the Backend (Terminal 1)

```bash
cd backend
source ../venv/bin/activate
uvicorn main:app --reload --port 8000
```

- API base URL: `http://127.0.0.1:8000`
- Health check: `http://127.0.0.1:8000/health`

### 2. Start the Frontend (Terminal 2)

```bash
cd frontend
npm run dev
```

- UI URL: `http://127.0.0.1:5173`

---

## Testing & Benchmarks

### Backend Unit Tests

```bash
source venv/bin/activate
pytest backend/tests/ -v
```

### PII Evaluation Benchmark

```bash
cd backend
source ../venv/bin/activate
python tests/evaluate_pii_benchmark.py --engine gliner --model fastino/gliner2-privacy-filter-PII-multi --threshold 0.40 --samples 500 --full-dataset
```

### Frontend Lint & Build

```bash
cd frontend
npm run lint
npm run build
```
