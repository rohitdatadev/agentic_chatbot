# Hybrid Memory Implementation Plan

## Goal
Implement hybrid memory to maintain conversation continuity across long chats while preserving complete chat history.

## Memory Components

1. **Recent Messages:** Keep the latest messages in full for immediate context.
2. **Conversation Summary:** Summarize older messages and update the summary as conversations grow.
3. **Structured Memory:** Store important facts, user preferences, project details, and decisions.
4. **Historical Retrieval:** Retrieve relevant older messages using embeddings when needed.

## Implementation Phases

### Phase 1: Conversation History
- Store all messages persistently in PostgreSQL.
- Maintain conversation history using `thread_id`.
- Select recent messages for LLM context.

### Phase 2: Conversation Summarization
- Trigger summarization when the context approaches a token threshold.
- Preserve important facts, decisions, progress, and unresolved tasks.
- Store and incrementally update summaries.
- Keep original messages unchanged.

### Phase 3: Structured Memory
- Extract important facts from conversations.
- Store and update structured facts in PostgreSQL.
- Retrieve relevant facts when constructing LLM context.

### Phase 4: Historical Retrieval
- Generate embeddings for historical messages.
- Store embeddings using PostgreSQL with `pgvector`.
- Retrieve relevant messages based on the current query.

### Phase 5: Context Assembly
Construct the LLM context using:
- System prompt
- Conversation summary
- Relevant structured facts
- Recent messages
- Relevant retrieved historical messages

Apply token budgeting to keep the context within the model's limits.

### Phase 6: Testing and Evaluation
- Test continuity across long conversations.
- Verify recall of older facts and decisions.
- Check summary accuracy and prevent information loss.
- Measure token usage, latency, and retrieval relevance.
- Ensure conversation deletion and memory updates are handled correctly.

## Proposed Tech Stack
- **LLM:** Gemini
- **Orchestration:** LangGraph
- **LLM Integration:** LangChain
- **Database:** PostgreSQL
- **Vector Search:** pgvector
- **Backend:** FastAPI
- **Streaming:** Server-Sent Events (SSE)

## Success Criteria
- Full conversation history remains accessible in the UI.
- Long conversations remain within the configured context budget.
- Important facts and decisions remain available after summarization.
- Relevant historical messages can be retrieved when needed.
- Existing chat streaming and conversation management continue working.