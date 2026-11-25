# Hybrid Memory Technical Implementation Plan

## 1. Executive Summary

This document specifies the technical architecture and implementation roadmap for the **Hybrid Memory System** in the chatbot backend. 

The hybrid memory system is designed to provide:
- **Long-term Continuity:** Full recall across long conversations without exceeding LLM context window limits.
- **Strict Grounding:** Permanent adherence to user preferences, technical constraints, and architectural decisions.
- **Zero Streaming Latency Overhead:** All heavy memory operations (fact extraction, rolling summarization, and vector embedding generation) run **asynchronously in the background** after the chat stream completes.

---

## 2. The 4-Tier Memory Architecture

```
┌────────────────────────────────────────────────────────────────────────┐
│                        LLM CONTEXT WINDOW                              │
│                                                                        │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │ 1. Core System Prompt (Assistant Persona & Directives)           │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │ 2. Structured Memories (Known Facts, Constraints, Preferences)   │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │ 3. Rolling Conversation Summary (Compressed Older Turns)         │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │ 4. Semantically Retrieved Past Turns (pgvector Cosine Search)    │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │ 5. Recent Messages Window (Last 6 Raw Messages Verbatim)         │  │
│  └──────────────────────────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────────────────────┘
```

### Memory Tier Breakdown

| Tier | Component | Storage | Trigger / Update | Serving Role |
|---|---|---|---|---|
| **Tier 1** | **Recent Messages** | `messages` table | Immediately upon message save | Immediate conversational flow and direct follow-ups. |
| **Tier 2** | **Rolling Summary** | `conversations.summary` | Async background when turn count $> 10$ or tokens $> 3000$ | Compressed chronological narrative of pruned older turns. |
| **Tier 3** | **Structured Memory** | `structured_memories` table | Async background after each turn via Gemini structured output | Persistent rules, tech stack decisions, user profile, constraints. |
| **Tier 4** | **Episodic Retrieval** | `messages.embedding` (768d) | Query vector cosine match against messages outside the recent window | Pinpoint recall of specific past topics when asked. |

---

## 3. Dual-Loop Execution Lifecycle

To guarantee instant streaming responses to the user (~200ms TTFT), the architecture strictly decouples **Reading** from **Writing**:

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant API as FastAPI (/api/chat)
    participant DB as PostgreSQL + pgvector
    participant LLM as Gemini 2.5 Flash (Main Model)
    participant BG as Background Task Dispatcher
    participant WorkerLLM as Gemini 2.5 Flash Lite (Extraction)

    Note over User, DB: LOOP 1: REAL-TIME SERVING PATH (Low Latency)
    User->>API: POST /api/chat { thread_id, content }
    API->>DB: Save incoming user message
    
    par Parallel Context Fetch
        API->>DB: Fetch last 6 recent messages
        API->>DB: Fetch conversation summary
        API->>DB: Fetch structured facts for thread
        API->>DB: Vector search for top-k matching older messages
    end
    DB-->>API: Returns context components
    
    API->>LLM: Stream assembled prompt via astream_events
    LLM-->>User: Server-Sent Events (SSE) token stream

    Note over User, DB: LOOP 2: ASYNC MEMORY MAINTENANCE (Background)
    API-)BG: Dispatch background tasks (after stream completion)
    
    par Async Vector Embedding
        BG->>DB: Generate & store embeddings (text-embedding-004) for user + assistant messages
    and Async Structured Fact Extraction
        BG->>WorkerLLM: Extract facts/preferences from the latest turn
        WorkerLLM-->>BG: Return ExtractedFacts
        BG->>DB: Upsert into structured_memories
    and Async Rolling Summarization
        BG->>WorkerLLM: If message count > 10, summarize older messages
        WorkerLLM-->>BG: Return updated summary
        BG->>DB: Update conversations.summary
    end
```

---

## 4. Database Schema & Data Modeling

### 4.1 Prerequisites
- PostgreSQL 17 + `pgvector` extension.
- Python driver: `pgvector>=0.3.6` registered with `psycopg_pool`.

### 4.2 Migration DDL SQL

```sql
-- 1. Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- 2. Enhance messages table with embeddings and token counts
ALTER TABLE messages 
    ADD COLUMN IF NOT EXISTS embedding vector(768),
    ADD COLUMN IF NOT EXISTS token_count INT DEFAULT 0;

-- 3. HNSW vector index for high-speed approximate nearest neighbor search
CREATE INDEX IF NOT EXISTS idx_messages_embedding 
    ON messages USING hnsw (embedding vector_cosine_ops);

-- 4. Structured Facts / Long-term Memory Table
CREATE TABLE IF NOT EXISTS structured_memories (
    id VARCHAR(255) PRIMARY KEY,
    conversation_id VARCHAR(255) NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    category VARCHAR(100) NOT NULL,          -- e.g. 'preference', 'constraint', 'decision', 'project'
    key VARCHAR(100) NOT NULL,               -- e.g. 'frontend_stack', 'docker_policy'
    value TEXT NOT NULL,                     -- e.g. 'React 19 + Vite with Vanilla CSS'
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    CONSTRAINT uq_conv_key UNIQUE (conversation_id, key)
);

CREATE INDEX IF NOT EXISTS idx_memories_conv_id ON structured_memories(conversation_id);
CREATE INDEX IF NOT EXISTS idx_memories_category ON structured_memories(category);
```

---

## 5. Pydantic Models & Extraction Prompts

### 5.1 Extraction Schema (Flexible Category with Guided Taxonomy)

```python
from typing import List
from pydantic import BaseModel, Field

class ExtractedFact(BaseModel):
    category: str = Field(
        description=(
            "A concise, lowercase category name (e.g., 'preference', 'constraint', "
            "'decision', 'project', 'user_profile'). Reuse standard categories whenever "
            "possible. Only create a new category if the information absolutely does not fit."
        )
    )
    key: str = Field(
        description=(
            "Unique snake_case identifier for this specific fact (e.g., 'frontend_framework', "
            "'db_choice', 'user_role'). If the user updates or changes their mind, use the "
            "EXACT same key so the old fact gets overwritten."
        )
    )
    value: str = Field(
        description="A clear, concise 1-sentence statement of the fact, decision, or preference."
    )

class MemoryExtractionResult(BaseModel):
    facts: List[ExtractedFact] = Field(
        default_factory=list,
        description="List of newly established or updated facts from the latest conversation turn."
    )
```

### 5.2 Extraction System Prompt

```python
FACT_EXTRACTION_PROMPT = """
You are an expert memory extraction engine for an AI assistant.
Your goal is to inspect the latest user and assistant exchange and extract permanent facts, preferences, technical decisions, and constraints.

Guidelines:
1. Prefer standard categories:
   - "preference"   : User preferences regarding style, language, or tools.
   - "constraint"   : Hard technical or business limitations (e.g., "no Docker", "Python 3.11+ only").
   - "decision"     : Architectural or technical decisions agreed upon.
   - "project"      : Facts about the repository, product domain, or architecture.
   - "user_profile" : Information about the user's background or role.

2. Do NOT create redundant categories (e.g., avoid "tech_choice" when "decision" applies).
3. Do NOT extract temporary conversational filler, pleasantries, or ephemeral context.
4. If no new facts or decisions are present, return an empty list [].
5. Always use snake_case for keys.
6. When the user changes an earlier decision, use the exact same key to overwrite it.
"""
```

### 5.3 Rolling Summarization Prompt

```python
SUMMARY_PROMPT = """
You are an expert conversation summarizer.
Below is the existing summary of earlier conversation, followed by older messages that are now rolling out of the immediate window:

Existing Summary:
{existing_summary}

Messages to Integrate:
{messages_to_compress}

Instructions:
1. Synthesize the existing summary and new messages into a single, cohesive, dense summary paragraph.
2. Retain all critical context, milestones, unresolved questions, and key technical details.
3. Eliminate casual banter, greetings, and repetitive clarifications.
4. Output ONLY the updated summary paragraph without preamble.
"""
```

---

## 6. Dynamic Context Assembly & Token Budgeting

To ensure the prompt never exceeds context limits and maintains predictable performance, token budgets are allocated across memory tiers:

### 6.1 Token Budget Allocation (Target Context: ~8,000 Tokens)

| Component | Token Budget | Behavior When Exceeded |
|---|---|---|
| **System Directive** | ~400 tokens | Static, always present |
| **Structured Facts** | ~400 tokens | Formatted as bulleted key-value list; highest priority |
| **Rolling Summary** | ~600 tokens | Re-summarized if it exceeds threshold |
| **Retrieved Past Context** | ~800 tokens | Top 2–3 relevant snippets (similarity score $> 0.65$) |
| **Recent Messages** | ~2,500 tokens | Sliding window of last 6 messages verbatim |
| **Output Reserve** | ~3,300+ tokens | Available for the LLM to stream output |

### 6.2 Prompt Assembly Formatting

```python
def assemble_system_message(
    summary: str,
    facts: list[dict],
    retrieved_messages: list[dict]
) -> SystemMessage:
    sections = [SYSTEM_BASE_PROMPT]

    if facts:
        fact_lines = [f"- [{f['category'].upper()}] {f['key']}: {f['value']}" for f in facts]
        sections.append("### Active Constraints, Preferences & Facts:\n" + "\n".join(fact_lines))

    if summary:
        sections.append(f"### Summary of Earlier Conversation:\n{summary}")

    if retrieved_messages:
        retrieved_lines = [f"[{m['role'].capitalize()}]: {m['content']}" for m in retrieved_messages]
        sections.append("### Relevant Earlier Conversation Snippets (Retrieved via Search):\n" + "\n".join(retrieved_lines))

    return SystemMessage(content="\n\n".join(sections))
```

---

## 7. Implementation Roadmap & Phases

```mermaid
timeline
    title Execution Roadmap
    Phase 1 : Database & pgvector : Homebrew pgvector install, migration SQL, connection pool registration
    Phase 2 : Embedding Service : text-embedding-004 wrapper, cosine vector search excluding recent window
    Phase 3 : Structured Memory Engine : Fact extraction service with Gemini structured output, PostgreSQL upsert
    Phase 4 : Rolling Summarizer : Threshold-based background summarization updating conversations.summary
    Phase 5 : Context Assembler : Multi-tier prompt assembly with token budgeting
    Phase 6 : Router & Background Tasks : Update chat_router.py with SSE streaming and async post-processing
    Phase 7 : Entrypoint Unification : Rewire main.py to use modular app/ architecture with lifespan
    Phase 8 : Testing & Validation : Verification of recall, fact updates, and latency benchmarks
```

### Detailed Phase Tasks

#### Phase 1: Database & pgvector Migration
- Install `pgvector` formula via Homebrew (`brew install pgvector`).
- Update `backend/requirements.txt` to include `pgvector>=0.3.6`.
- Update `backend/app/database.py` to:
  - Execute migration SQL (`CREATE EXTENSION vector`, `structured_memories` table, `embedding` column on `messages`).
  - Register `pgvector.psycopg.register_vector_async` upon pool creation.

#### Phase 2: Embedding Service & Semantic Retrieval
- Create `backend/app/services/embedding_service.py`:
  - `generate_embedding(text: str) -> list[float]` using `models/text-embedding-004`.
  - `save_message_embedding(message_id: str, embedding: list[float])`.
  - `search_relevant_messages(conv_id: str, query_vector: list[float], limit=3, exclude_recent=6)`.

#### Phase 3: Structured Memory Engine
- Create `backend/app/services/memory_service.py`:
  - Implement `extract_facts_from_turn(user_msg, assistant_msg) -> list[ExtractedFact]`.
  - Implement `upsert_facts(conv_id, facts: list[ExtractedFact])`.
  - Implement `get_active_facts(conv_id) -> list[dict]`.

#### Phase 4: Rolling Summarizer
- Create `backend/app/services/summary_service.py`:
  - Implement `maybe_update_summary(conv_id: str)`: checks if message count $\ge 10$ and compresses older messages.
  - Updates `conversations.summary` in PostgreSQL.

#### Phase 5: Dynamic Context Assembler
- Create `backend/app/services/context_assembler.py`:
  - Assembles system prompt with facts, summary, retrieved historical turns, and recent messages.

#### Phase 6: Router & Background Tasks
- Update `backend/app/routes/chat_router.py`:
  - Fetch context synchronously (facts, summary, vector search, recent messages).
  - Stream response to user via SSE.
  - On stream completion, dispatch `asyncio.create_task`:
    - Embeddings generation for user & assistant messages.
    - Fact extraction & upsert.
    - Check and update rolling summary.
    - Auto-titling.

#### Phase 7: Server Unification
- Update `backend/main.py`:
  - Replace legacy `InMemorySaver` standalone code with modular `app` routers (`chat_router`, `conversations_router`) and `lifespan` database management.

#### Phase 8: Testing & Verification
- Test scenarios:
  1. **Preference recall:** Tell the bot a strict constraint in Turn 1; verify it respects it in Turn 15.
  2. **Contradiction handling:** Update a preference; verify the old key is overwritten.
  3. **Deep history search:** Query a topic discussed 20 turns ago; verify vector search retrieves the exact turn.
  4. **Latency check:** Verify Time to First Token (TTFT) remains $< 300\text{ms}$.
