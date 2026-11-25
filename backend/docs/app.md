# Application Functionality

A concise summary of all features and capabilities available in the application.

---

## 1. Core Chat & Streaming
- **Token-by-Token Streaming**: Responses stream in real time using Server-Sent Events (SSE) with minimal latency.
- **Rich Markdown Formatting**: Supports code syntax highlighting, bullet points, headers, tables, and clickable links.
- **Copy to Clipboard**: Quick copy button on code blocks and AI responses.

## 2. Memory & Context
- **Multi-Turn Continuity**: Remembers prior questions and answers within a session using `thread_id`.
- **System Prompt Guidance**: Enforces natural, concise, and structured responses without hallucinating.
- **Context Summarization**: Manages long conversations by summarizing older turns while preserving recent history.

## 3. Conversation Management
- **New Chat Creation**: Instant new conversation thread generation.
- **Sidebar History**: Browse, switch between, and view past chats.
- **Auto-Generated Titles**: Automatically titles conversations based on the initial message topic.
- **Delete Conversations**: Remove unwanted chat threads and their database history.

## 4. UI & Preferences
- **Dark / Light Mode**: Instant toggle between dark and light themes with saved preference.
- **Responsive Layout**: Collapsible sidebar optimized for both desktop and mobile screens.
- **Settings Modal**: Allows tweaking model temperature and reviewing system behavior.
- **State Persistence**: Conversations and history remain intact across page reloads.
