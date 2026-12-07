# Frontend Context

React 19 + Vite single-page chat interface communicating with the FastAPI backend over REST and SSE.

## Stack

- **Framework:** React 19 (`react`, `react-dom`), Vite 8
- **Icons & Linting:** `lucide-react`, `oxlint`

## Directory Layout

- `src/App.jsx` — Root application state, thread management, and SSE streaming client.
- `src/components/` — UI components:
  - `Sidebar.jsx` — Conversation history list and thread switching.
  - `Header.jsx` — Active thread header and controls.
  - `MessageList.jsx` & `MarkdownRenderer.jsx` — Message feed with markdown/code rendering.
  - `Composer.jsx` — Auto-expanding prompt input.
  - `EmptyState.jsx` — New conversation landing view.
  - `SettingsModal.jsx` — UI/theme/settings modal.
  - `ExtensionsModal.jsx` — Curated MCP extensions catalog modal (install, enable/disable, uninstall).
- `src/App.css`, `src/index.css` — Application styling and theming.
- `index.html`, `vite.config.js`, `package.json` — Vite entry and scripts.

## Key Commands

- **Dev server (`http://127.0.0.1:5173`):** `npm run dev`
- **Production build:** `npm run build`
- **Lint:** `npm run lint`

## Backend Integration

- Expects FastAPI backend running at `http://127.0.0.1:8000` (CORS enabled for dev).
- Streams assistant responses via SSE from `/api/chat` (handling `delta`, `title`, `tool_status` live progress labels, `approval_required` HITL prompts, and `error` payloads) and resumes approvals via `POST /api/approvals`.
