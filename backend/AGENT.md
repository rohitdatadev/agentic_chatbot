# Backend Context

Python FastAPI service powering SSE chat streaming, LangGraph orchestration, 4-tier hybrid memory, and PII protection.

## Stack

- **API & Orchestration:** FastAPI, Uvicorn, LangGraph (tool-calling ReAct loop), Portkey AI (`ChatOpenAI` via `https://portkey.syngenta.com/v1`) & LangChain Google GenAI (`gemini-2.5-flash`, `gemini-embedding-001`)
- **Tools & Automation:** `browser-use` + Playwright (persistent Chromium profile), `ddgs` (DuckDuckGo), Google News RSS (`httpx` + `ElementTree`), `beautifulsoup4`
- **Storage & Memory:** PostgreSQL with `psycopg` (async pool) and `pgvector` (768-dim embeddings)
- **PII Protection:** `gliner2` (`fastino/gliner2-privacy-filter-PII-multi` @ threshold `0.40`) + regex safeguards + Presidio fallback

## Directory Layout

- `app/` — Core application package (`agent/`, `memory/`, `security/`, `tools/`, `routes/`, `services/`, `prompts/`, `models/`). See `app/AGENT.md` for detailed module context.
- `scripts/` — Utility scripts (e.g., `browser_login.py` for manual persistent-profile login).
- `main.py` — FastAPI entry point, lifespan DB initialization, CORS, router mounting, `/health`.
- `tests/` — Unit tests (`pytest`) and PII evaluation/tuning benchmarks (`evaluate_pii_benchmark.py`, `tune_pii_benchmark.py`, `TUNING_REPORT.md`, `DIAGNOSTIC_LOG.md`).
- `data/` — Benchmark datasets (`test_sentences.jsonl`).
- `docs/` — Design and run documentation (`memory.md`, `run.md`).
- `requirements.txt` — Python dependencies.
- `.env` — Runtime environment variables (`GOOGLE_API_KEY`, `DATABASE_URL`, etc.).

## Key Commands

- **Run server:** `source ../venv/bin/activate && uvicorn main:app --reload --port 8000`
- **Run unit tests:** `source ../venv/bin/activate && pytest tests/ -v`
- **Run PII benchmark:** `source ../venv/bin/activate && python tests/evaluate_pii_benchmark.py --engine gliner --model fastino/gliner2-privacy-filter-PII-multi --threshold 0.40 --samples 500 --full-dataset`
