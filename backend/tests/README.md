# Failure Modes & Test Strategy Architecture

This document maps out **every critical step in the conversational pipeline where errors, leaks, or hallucinations can occur**, along with the corresponding test suite designed to guard against them.

---

## 1. End-to-End Failure Modes Architecture Diagram

```mermaid
flowchart TD
    subgraph S1["1. Inbound Processing & PII Gateway"]
        A["Incoming User Prompt"] --> B["Presidio Analyzer & NER"]
        B -->|Mistake 1.1| F1["❌ PII Leak: Missed name/email/phone<br/>(False Negative sent to LLM)"]
        B -->|Mistake 1.2| F2["❌ Over-Masking: Tech terms or code<br/>masked as PERSON (False Positive)"]
        B --> C["PII Vault Assignment"]
        C -->|Mistake 1.3| F3["❌ Coreference Mismatch:<br/>Same entity gets different tags across turns"]
        C --> D["Anonymized Prompt: <PERSON_1>..."]
    end

    subgraph S2["2. Parallel Context Assembly (Read Path)"]
        D --> E["assemble_context()"]
        
        E --> T4["Tier 4: pgvector Semantic Search"]
        T4 -->|Mistake 2.1| F4["❌ Redundant Window Leak:<br/>Pulls turns already in the 6-msg sliding window"]
        T4 -->|Mistake 2.2| F5["❌ Negation Blindness:<br/>Cosine match on opposite polarity (e.g. 'not MongoDB' vs 'use MongoDB')"]
        T4 -->|Mistake 2.3| F6["❌ Alphanumeric & Code Blindness:<br/>Exact error codes/ports shredded into subwords (ERR_4091)"]
        T4 -->|Mistake 2.4| F7["❌ Cross-Topic Semantic Bleed:<br/>Near-duplicate concepts collide (JWT vs SSL expiry)"]
        T4 -->|Mistake 2.5| F8["❌ Chronological Blindness:<br/>Retrieves revoked/superseded Turn 2 decision"]
        T4 -->|Mistake 2.6| F9["❌ Similarity Floor False Drop:<br/>Valid rephrased query scored < 0.65 and dropped"]

        E --> T3["Tier 3: Active Structured Facts"]
        T3 -->|Mistake 2.7| F10["❌ Duplicate / Conflicting Facts:<br/>Contradictory facts active due to key divergence"]

        E --> T2["Tier 2: Rolling Summary"]
        T2 -->|Mistake 2.8| F11["❌ Summary Drift:<br/>Distortion/hallucination in compressed narrative"]

        E --> AS["Token Budgeting & Jinja2 Template"]
        AS -->|Mistake 2.9| F12["❌ Token Budget Blowout:<br/>Prompt exceeds context window (>8,000 tokens)"]
    end

    subgraph S3["3. LLM Streaming & De-Anonymization"]
        AS --> LLM["Google Gemini 2.5 Flash"]
        LLM --> STREAM["SSE Token Stream"]
        STREAM -->|Mistake 3.1| F13["❌ Chunk Split Failure:<br/>Tag split across chunks &lt;PER + SON_1&gt; leaks raw tag"]
        STREAM -->|Mistake 3.2| F14["❌ Hallucinated Placeholders:<br/>LLM outputs imaginary tag &lt;EMAIL_99&gt; not in vault"]
        STREAM --> DEANON["StreamingDeanonymizer Buffer"]
        DEANON --> OUT["Rendered Client Response"]
    end

    subgraph S4["4. Background Maintenance (Write Path)"]
        OUT --> BG["Async Post-Chat Worker"]
        
        BG --> EMB["Vector Embeddings (text-embedding-004)"]
        EMB -->|Mistake 4.1| F15["❌ Privacy Leak: Raw PII sent to embedding API<br/>instead of anonymized tokens"]
        
        BG --> EXTRACT["Fact Extraction (Gemini Structured Output)"]
        EXTRACT -->|Mistake 4.2| F16["❌ Noise as Facts: Casual chit-chat saved as permanent rule"]
        EXTRACT -->|Mistake 4.3| F17["❌ Key Divergence: Updated preference saved under a new key<br/>instead of overwriting old key"]
        
        BG --> SUMM["Rolling Summarizer (Turn count >= 10)"]
        SUMM -->|Mistake 4.4| F18["❌ Critical Fact Pruning: Key constraints dropped during compression"]
    end

    style F1 fill:#ffebee,stroke:#c62828,color:#b71c1c
    style F2 fill:#ffebee,stroke:#c62828,color:#b71c1c
    style F3 fill:#ffebee,stroke:#c62828,color:#b71c1c
    style F4 fill:#ffebee,stroke:#c62828,color:#b71c1c
    style F5 fill:#ffebee,stroke:#c62828,color:#b71c1c
    style F6 fill:#ffebee,stroke:#c62828,color:#b71c1c
    style F7 fill:#ffebee,stroke:#c62828,color:#b71c1c
    style F8 fill:#ffebee,stroke:#c62828,color:#b71c1c
    style F9 fill:#ffebee,stroke:#c62828,color:#b71c1c
    style F10 fill:#ffebee,stroke:#c62828,color:#b71c1c
    style F11 fill:#ffebee,stroke:#c62828,color:#b71c1c
    style F12 fill:#ffebee,stroke:#c62828,color:#b71c1c
    style F13 fill:#ffebee,stroke:#c62828,color:#b71c1c
    style F14 fill:#ffebee,stroke:#c62828,color:#b71c1c
    style F15 fill:#ffebee,stroke:#c62828,color:#b71c1c
    style F16 fill:#ffebee,stroke:#c62828,color:#b71c1c
    style F17 fill:#ffebee,stroke:#c62828,color:#b71c1c
    style F18 fill:#ffebee,stroke:#c62828,color:#b71c1c
```

---

## 2. Failure Modes Breakdown & Test Matrix

| Component | Failure Mode | Impact | Test File |
|---|---|---|---|
| **PII Gateway** | False Negative (Missed PII) | Real email, name, or phone leaks to Gemini API | `test_pii.py` |
| **PII Gateway** | Streaming Token Splitting | Broken tag (`<PER` + `SON_1>`) displays raw bracket to user | `test_pii.py` |
| **PII Gateway** | Coreference Inconsistency | Same user gets `<PERSON_1>` in Turn 1 and `<PERSON_2>` in Turn 3 | `test_pii.py` |
| **RAG Retrieval** | Window Overlap Duplication | Recent messages already in sliding window retrieved via vector search, wasting prompt tokens | `test_rag_retrieval.py` |
| **RAG Retrieval** | Stale / Revoked Decision | Outdated architecture decision from Turn 2 retrieved despite being superseded in Turn 5 | `test_rag_retrieval.py` |
| **RAG Retrieval** | Similarity Threshold Failure | Irrelevant turns with similarity < 0.65 pollute context | `test_rag_retrieval.py` |
| **RAG Retrieval** | Negation & Polarity Inversion | Query "why not use X" matches positive "let's use X" with high cosine score | `test_rag_retrieval.py` |
| **RAG Retrieval** | Alphanumeric & Code Blindness | Dense embeddings fail on exact error codes (`ERR_4091`) or port numbers | `test_rag_retrieval.py` |
| **RAG Retrieval** | Cross-Topic Semantic Bleed | Near-duplicate concepts (JWT expiry vs SSL expiry) pull the wrong technical context | `test_rag_retrieval.py` |
| **Fact Extraction** | Noise & Pleasantries Extraction | Bot saves `"User said thanks"` or `"User likes coding"` as permanent facts | `test_memory_extraction.py` |
| **Fact Extraction** | Contradiction / Key Collision | User updates preference, but LLM fails to reuse identical key, leaving contradictory facts active | `test_memory_extraction.py` |
| **Summarizer** | Information Loss / Drift | Summarizer drops hard architectural constraints during compression | `test_summary_service.py` |
| **Context Assembler** | Token Budget Overflow | Assembled prompt exceeds allocated budgets (Facts > 500, Summary > 700, RAG > 900) | `test_context_assembler.py` |
| **Privacy at Rest** | Raw Embedding Leak | Unmasked text sent to Google Embeddings API | `test_pii.py` |

---

## 3. Deep-Dive: How Vector Embedding Search Gives the Wrong Results

Dense vector embeddings represent text as high-dimensional coordinates (`vector(768)`). While powerful for capturing semantic concepts, **pure vector similarity search regularly makes predictable mistakes**:

```mermaid
flowchart TD
    subgraph QUERY["Incoming User Query"]
        Q["'Why did we decide NOT to use MongoDB?'"]
    end

    subgraph EMB_SPACE["Embedding Vector Space (pgvector Cosine Search)"]
        direction TB
        Q -->|Generates 768d Vector| QV["Query Vector (Dense Semantics: database, decision, MongoDB)"]
        
        QV -->|Mistake A: Negation Blindness<br/>Cosine: 0.89 ❌| V1["Past Turn 2: 'Let's use MongoDB for everything!'"]
        QV -->|Mistake B: Semantic Bleed<br/>Cosine: 0.72 ❌| V2["Past Turn 7: 'Document storage in CouchDB vs DynamoDB'"]
        QV -->|Mistake C: Asymmetric Short Query<br/>Cosine: 0.58 (Dropped!) ❌| V3["Past Turn 1: 'Strict constraint: We are never using MongoDB'"]
    end

    subgraph PROMPT_INJECTION["Injected into Context Window"]
        V1 --> BAD_CONTEXT["### Relevant Earlier Discussion:<br/>[User]: Let's use MongoDB for everything!"]
        BAD_CONTEXT --> LLM_CONFUSION["❌ Hallucination: LLM assumes MongoDB was approved!"]
    end

    subgraph ARCH_DEFENSE["How the 4-Tier Hybrid Architecture Defends Against This"]
        T3_DEFENSE["🛡️ Tier 3 Structured Facts Override:<br/>Active Constraints: - [CONSTRAINT] db_policy: NEVER use MongoDB<br/>System Prompt Directive: 'Strictly adhere to known facts & constraints over historical snippets'"]
        T3_DEFENSE --> TRUTH["Grounded Truth Prevails!"]
    end

    style V1 fill:#ffebee,stroke:#c62828,color:#b71c1c
    style V2 fill:#fff3e0,stroke:#ef6c00,color:#e65100
    style V3 fill:#ffebee,stroke:#c62828,color:#b71c1c
    style LLM_CONFUSION fill:#ffebee,stroke:#c62828,color:#b71c1c
    style TRUTH fill:#e8f5e9,stroke:#2e7d32,color:#1b5e20
```

### The 6 Core Failure Modes of Embedding Similarity Search:

#### 1. Negation Blindness (Polarity Inversion)
* **The Failure:** Embedding models embed semantic *topics*, not logical booleans.
* **Example:** *"Why did we decide NOT to use MongoDB?"* and *"Let's use MongoDB"* share almost identical vocabulary (`MongoDB`, `use`, `decide`). 
* **The Result:** Cosine similarity can exceed `0.85+`, pulling a historical message that advocates the exact opposite of what the user requested.

#### 2. Alphanumeric & Code Token Fragmentation
* **The Failure:** Dense embedding models are trained on natural language. Arbitrary alphanumeric strings like error codes (`ERR_4091`), ports (`9042`), UUIDs, and function names (`verify_jwt_token()`) are split into subword fragments (e.g. `['ERR', '_', '40', '91']`).
* **The Result:** Searching for *"What was error code ERR_4091?"* produces low similarity scores and fails to retrieve the past turn, or matches an unrelated error code like `ERR_1002`.

#### 3. Cross-Topic Semantic Bleed (Topic Collision)
* **The Failure:** When multiple distinct technical components share similar terminology (e.g., "expiration", "timeout", "token").
* **Example:**
  - Turn 4: *"JWT token expiration is 15 minutes."*
  - Turn 9: *"Redis cache TTL expires in 1 hour."*
  - Turn 14: *"SSL certificate expires in 90 days."*
* **The Result:** A query for *"What was our token expiration?"* might pull the SSL certificate turn or Redis turn if their sentence lengths or word densities scored slightly higher.

#### 4. Chronological Blindness (Zombie / Superseded Decisions)
* **The Failure:** Pure vector cosine similarity has zero awareness of time or sequence.
* **Example:**
  - Turn 2: *"Let's use Celery with RabbitMQ for background tasks."*
  - Turn 8: *"We abandoned Celery and switched to native FastAPI asyncio tasks."*
* **The Result:** In Turn 15, asking *"What background worker are we using?"* retrieves Turn 2 with high similarity (`0.88`) because it explicitly mentions *"background worker Celery"*, injecting an obsolete decision into the prompt.

#### 5. Asymmetric Query-Length Mismatch
* **The Failure:** Dense vectors for very short queries (e.g. *"Which port?"*) are diffuse and low-entropy.
* **The Result:** A short query may have lower similarity (`0.58`) with the actual 100-word Kafka architecture paragraph than with a casual sentence like *"Which port of the ship was damaged?"*, dropping the relevant turn below the `0.65` threshold.

#### 6. Question-to-Question vs Question-to-Answer Collision
* **The Failure:** A user query like *"How do we configure database connection pooling?"* has higher vector similarity to an **earlier user question** (*"How should we configure database connection pooling?"*) than to the **assistant's technical response** that actually answered it!
* **The Result:** Vector search pulls the past question rather than the past solution.

---

## 4. How the 4-Tier Hybrid Architecture Defends Against These Failures

| Embedding Failure Mode | Architectural Defense in Code |
|---|---|
| **Negation Blindness** | **Tier 3 Structured Facts Override:** The system prompt explicitly enforces that `### Known Facts, Constraints & Preferences` take strict precedence over `### Relevant Earlier Discussion`. |
| **Chronological Supersession** | **Upsert-by-Key in `structured_memories`:** New decisions overwrite old keys in PostgreSQL, ensuring outdated decisions are purged from active memory. |
| **Recent Window Bleed** | **Sliding Window Exclusion Clause:** Vector search SQL explicitly executes `AND id NOT IN (SELECT id FROM messages ... LIMIT 6)` to eliminate duplication. |
| **Similarity Noise (< 0.65)** | **Strict Score Floor:** Candidate matches below `SIMILARITY_THRESHOLD = 0.65` are discarded before prompt assembly. |
| **Alphanumeric & Port Blindness** | **Hybrid Full-Text Search (Future / Next Step):** Combining `pgvector` with PostgreSQL `tsvector` keyword search using Reciprocal Rank Fusion (RRF). |

---

## 5. How to Run the Test Suite

Run all tests:
```bash
pytest backend/tests/ -v
```

Run specific test modules:
```bash
pytest backend/tests/test_pii.py -v
pytest backend/tests/test_memory_extraction.py -v
pytest backend/tests/test_rag_retrieval.py -v
pytest backend/tests/test_context_assembler.py -v
pytest backend/tests/test_summary_service.py -v
```

