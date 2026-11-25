# System Architecture

A high-level overview of the application architecture, components, and data flow.

---

## 1. Tech Stack

| Layer | Technology | Role |
|---|---|---|
| **Frontend** | React 19 + Vite | Fast, responsive single-page chat UI |
| **Icons & UI** | Lucide React + Vanilla CSS | Minimalist, clean theme (Dark/Light mode) |
| **Backend API** | FastAPI (Python 3.11+) | Asynchronous REST and SSE streaming endpoints |
| **Orchestration** | LangGraph & LangChain | Conversational state graph, context assembly, and streaming |
| **LLM Provider** | Google Gemini (`ChatGoogleGenerativeAI`) | Generates answers (`gemini-2.5-flash` / `gemini-2.5-flash-lite`) |
| **Persistence** | PostgreSQL + `psycopg_pool` | Checkpoints (`AsyncPostgresSaver`), threads, and message history |

---

## 2. Architecture Diagram

```
[ React 19 UI ] 
      │
      │ 1. POST /api/chat { thread_id, messages }
      ▼
[ FastAPI Server ] ──> CORS Middleware & Pydantic Validation
      │
      │ 2. Passes state to LangGraph
      ▼
[ LangGraph StateGraph ] 
      │ ── Uses `thread_id` checkpointer for session state
      │ ── Injects System Prompt + history + recent context
      ▼
[ Google Gemini LLM ]
      │
      │ 3. Tokens emitted chunk-by-chunk via `astream_events`
      ▼
[ SSE Streaming Response ] ──> data: {"delta": "..."}
      │
      ▼
[ React UI ] ──> Renders tokens in real time, stops cursor on `[DONE]`
```

---

## 3. How Components Are Used

- **FastAPI (`main.py` & `app/routes`)**:
  - Serves `/api/chat` as a `StreamingResponse` using Server-Sent Events (`text/event-stream`).
  - Provides conversation management endpoints (`/api/conversations`).

- **LangGraph (`app/graph/workflow.py`)**:
  - Manages multi-turn memory using a state graph keyed by `thread_id`.
  - Maintains conversation history, appends system instructions, and handles context windowing/summarization.

- **PostgreSQL Persistence (`app/database.py`)**:
  - Stores conversation metadata (title, created timestamp, summary).
  - Persists messages and LangGraph checkpoints for durable reload after refresh or server restart.

- **React Frontend (`src/App.jsx`)**:
  - Consumes the SSE stream using `ReadableStream` reader.
  - Updates the active message bubble token by token.
  - Renders Markdown, syntax highlighting, and provides sidebar thread navigation.
