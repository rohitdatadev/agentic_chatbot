# rohitp — Project Context

Fullstack AI chatbot with 4-tier hybrid memory (PostgreSQL + pgvector), real-time PII masking/deanonymization, web/news search tools, and browser automation.

## Repository Layout

- `backend/` — FastAPI + LangGraph ReAct agent (Portkey / Gemini API), `browser-use` + Playwright automation, zero-key web/news search (`ddgs`, Google News RSS), PII masking (`Fastino GLiNER2` + regex/Presidio), and PostgreSQL/pgvector memory services. See `backend/AGENT.md`.
- `frontend/` — React 19 + Vite chat UI with SSE streaming (including live tool status), markdown rendering, and conversation sidebar. See `frontend/AGENT.md`.
- `venv/` — Shared Python 3.13 virtual environment for backend runtime and tests.

## Quick Start

- **Backend (`http://127.0.0.1:8000`):** `cd backend && source ../venv/bin/activate && uvicorn main:app --reload --port 8000`
- **Frontend (`http://127.0.0.1:5173`):** `cd frontend && npm run dev`
- **Tests:** `source venv/bin/activate && pytest backend/tests/ -v`

## Conventions

- Keep hierarchical context in `AGENT.md` files: root (`AGENT.md`) -> service (`backend/AGENT.md`, `frontend/AGENT.md`) -> implementation (`backend/app/AGENT.md`).
- Never commit secrets (`backend/.env`) or persistent browser profiles (`backend/.browser_profile/`).
