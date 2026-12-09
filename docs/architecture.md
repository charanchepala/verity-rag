# VerityRAG architecture

## Browser and identity

The Next.js App Router serves the landing page, authentication forms, and protected workspace. The browser uses relative `/api` routes. Next.js rewrites those requests to FastAPI in local development, and the Nginx gateway handles them in Compose. The protected workspace layout resolves the current account against FastAPI before rendering. Each private API request independently resolves the caller.

During browser authentication, FastAPI issues an expiring, signed HTTP-only session cookie with SameSite=Lax. State-changing browser requests include a custom header. Credentialed CORS accepts explicit configured origins only, and production TLS uses a Secure cookie. Passwords use scrypt. Logout clears the browser cookie. API clients can also use expiring bearer credentials.

## Documents, conversations, and verification

PDF ingestion validates limits, extracts page-aware text, and stores vectorized chunks. The upload remains in progress while extraction and indexing complete. The document and embeddings become visible after the ingestion transaction commits. Document removal is a retained soft delete and requires linked conversations to be removed first. Document removal and session creation lock the same owned document row to serialize that dependency check.

Conversations are scoped to one owned document. The pipeline retrieves dense and sparse evidence, generates a draft with Groq, and checks citation validity and claim-level grounding. The independent release guard determines the answer and releasable sources. The chat adapter checks the released text, status, scope, and cited sources again before persistence. One transaction commits both messages and updates conversation activity.

The browser renders released assistant text as Markdown with HTML disabled. Citation links open evidence already released by FastAPI. The workspace shows provenance, coverage, retrieval counts, execution outcome and timing from stored RAG metadata.

## Activity and evaluation

Dashboard counts, recent activity, and verification outcomes are queried from the account's documents and conversations. The operator benchmark compares retrieval against the sample corpus judgments. A saved run belongs to the owner of its benchmark document. Retrieval-only reports leave generation results empty. The evaluation view displays recorded metrics and distinguishes incomplete generation runs.

## Database design

```mermaid
erDiagram
    USER ||--o{ DOCUMENT : owns
    USER ||--o{ CHAT_SESSION : owns
    DOCUMENT ||--o{ DOCUMENT_CHUNK : indexes
    DOCUMENT ||--o{ CHAT_SESSION : scopes
    DOCUMENT ||--o{ BENCHMARK_RUN : measures
    CHAT_SESSION ||--o{ CHAT_MESSAGE : orders
    CHAT_MESSAGE ||--o{ EVALUATION_RESULT : "legacy metrics"
```

Document chunks store page ranges and vector embeddings. Chat messages use consecutive per-session sequence numbers and assistant messages persist validated JSON metadata. Benchmark runs store measured reports separately from per-message evaluation records.

## Deployment

Docker Compose starts pgvector, an Alembic migration job, the API, the Next.js application, and a loopback gateway. Uploads and embedding caches use dedicated volumes. The runtime accepts a per-process Groq request budget and the gateway limits auth request rate and upload size. Groq credentials, database credentials, and signing keys remain server-side.
