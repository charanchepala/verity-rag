# VerityRAG

VerityRAG is a document-scoped knowledge assistant. Upload a text-based PDF, ask a question, and inspect the source passages and page ranges behind a verified answer.

PDF search finds passages, while a standard language-model chat can produce unsupported claims. VerityRAG combines retrieval with claim-level verification, commits a safe release outcome, and gives the reader the evidence needed to check the answer.

![VerityRAG workspace showing a verified answer and expanded cross-page citation from the live benchmark smoke test](docs/workspace.png)

[Mobile workspace screenshot](docs/workspace-mobile.png)

## Features and stack

- Next.js App Router, TypeScript and CSS provide an authenticated workspace, document library, conversation history and light and dark themes.
- FastAPI, Pydantic and SQLAlchemy implement account-scoped API operations, versioned RAG metadata and atomic chat writes.
- PostgreSQL with pgvector stores embeddings alongside full-text indexes, document and chat ownership, and saved evaluation runs. Alembic manages schema changes.
- FastEmbed indexes page-aware chunks. Reciprocal Rank Fusion combines vector and full-text search before Groq generation and claim-level grounding.
- Docker Compose and Nginx provide a same-origin deployment. GitHub Actions runs backend regressions, frontend checks and the isolated browser workflow.

```text
backend/   FastAPI, RAG pipeline, migrations, benchmarks, Python tests
frontend/  Next.js pages, components, API client, Playwright tests
deploy/    Nginx gateway configuration
docs/      Architecture, security, screenshots and staging manifest
.github/   Continuous integration
```

## System architecture

```mermaid
flowchart LR
    Browser --> Gateway["Next.js rewrite or Nginx"]
    Gateway --> Next["Next.js workspace"]
    Gateway --> API["FastAPI"]
    Next --> API
    API --> DB["PostgreSQL + pgvector"]
    API --> Store["PDF and embedding cache volumes"]
    API --> Groq["Groq generation and semantic verification"]
```

## How answers are verified

```mermaid
flowchart LR
    PDF["PDF"] --> Chunks["Page-aware chunks"]
    Chunks --> DB["PostgreSQL + pgvector"]
    Chat["Document chat"] --> Search["Hybrid retrieval"]
    DB --> Search
    Search --> Draft["Groq draft"]
    Draft --> Verify["Citation and claim verification"]
    Verify --> Guard["Independent release guard"]
    Guard --> Pair["Atomic message pair"]
```

Hybrid search combines vector similarity and PostgreSQL full-text ranking. The verification service checks citations, maps factual claims to evidence, and combines deterministic and model-based grounding. The independent release guard controls the answer and source passages. When evidence is insufficient, the API returns a canonical abstention. Rejection and verification failures produce a safe fallback.

Each conversation belongs to one account and one document. Questions are evaluated independently against that document. The service validates the released payload and commits the question and assistant response together. Stored assistant metadata records the decision, cited passages, timings, and available token counts.

## Run locally

Use Python 3.13, Docker with Compose, and Node.js 20.9 or newer. Set the PostgreSQL credentials in the root `.env` using the root example and run `docker compose up -d db`.

From the repository root in PowerShell, create the virtual environment and install the dependencies.

```powershell
if (!(Test-Path .venv\Scripts\python.exe)) { python -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
if (!(Test-Path backend\.env)) { Copy-Item backend\.env.example backend\.env }
```

For an existing setup, keep your current environment file and add only the missing settings. Set `DATABASE_URL` in `backend/.env` to the local database URL. Generate `AUTH_SECRET` locally with Python's `secrets.token_urlsafe(48)` and set `GROQ_API_KEY` to your existing Groq credential. FastEmbed downloads the embedding model on the first startup and then reuses its local cache.

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a separate terminal, run `npm ci` and `npm run dev -- --hostname 127.0.0.1` from `frontend`. Open [the landing page](http://127.0.0.1:3000), create an account, upload a PDF, and start a conversation. The [sample knowledge base](backend/test_data/verity_knowledge_base.pdf) can be used to try “What does authorization determine?”

For a different backend origin, set the server-side `BACKEND_ORIGIN` using [the frontend example](frontend/.env.example) before building or starting Next.js.

The [workspace](http://127.0.0.1:3000/workspace) includes activity and verification counts, document management, conversations, evaluation runs, and settings. Browser login uses an HTTP-only cookie that survives reload until expiration or logout. The frontend and API share a browser origin through the Next.js rewrite. The [OpenAPI reference](http://127.0.0.1:8000/docs) describes the backend routes and bearer authentication for API clients.

Removing a document from the library requires removing its conversations first. The API retains the uploaded PDF and database records. Older development documents retain their existing owners.

## Regression and evaluation

Run these commands from `backend`. HTTP integration uses PostgreSQL at the configured URL, with migrations applied. It creates and cleans up its own accounts, document, and conversations, uses real embeddings, and mocks Groq.

```powershell
..\.venv\Scripts\python.exe run_phase8_regression.py
..\.venv\Scripts\python.exe test_chat_verification_contract.py
..\.venv\Scripts\python.exe test_chat_response_schemas.py
..\.venv\Scripts\python.exe -m pytest -q test_rag_metadata_adapter.py test_chat_question_service.py test_application_integration.py test_provider_budget.py
..\.venv\Scripts\python.exe evaluate.py --top-k 3
```

The evaluation command reports precision, recall, reciprocal rank, required-evidence coverage, and elapsed time for the upgraded benchmark document. Use `--document-id` with the ID of the sample knowledge base indexed with the current chunker if the historical benchmark ID is absent. `--live` opts in to three Groq generation checks, spaced 65 seconds apart, and reports release outcomes, cited chunks, token usage, and latency. Provider outages remain visible as evaluation failures. The runtime has a configurable per-process Groq request budget and disables SDK retries.

On the bundled sample PDF, the four-question cross-page benchmark returned mean precision@3 of 0.50, recall@3 of 1.00 and mean reciprocal rank of 1.00. All four questions retrieved the required evidence. The earlier three-question Groq benchmark used two supported cases and one unsupported case. Results in [the release report](FINAL_RELEASE_REPORT.md) distinguish each new run from historical measurements. This benchmark measures a small, curated document and question set.

To populate the evaluation dashboard, upload the sample knowledge base and use its document ID in `evaluate.py --document-id <uuid> --top-k 3 --save`. Add `--live` for the generation and verification cases. The results appear only for the document owner. The dashboard reports an empty state until there is a saved run.

From `frontend`, run `npm run typecheck`, `npm run lint`, and `npm run build`. For the browser workflow, install Chromium with `npx playwright install chromium` and then run the suite from `backend` using the completed frontend build.

```powershell
..\.venv\Scripts\python.exe run_browser_e2e.py
```

Set `VERITY_BROWSER_CHANNEL=chrome` in the test process to use an installed Chrome. The suite starts isolated loopback servers on ports 3110, 3111, and 8110 and uses temporary accounts and uploads. Add `--live` to exercise two benchmark questions with Groq. Routine runs mock model calls and keep real PDF ingestion, retrieval, verification, and PostgreSQL persistence.

## Container deployment

In the root environment file, set `VERITY_DATABASE_URL` with the Compose host `db`, `AUTH_SECRET`, and `GROQ_API_KEY`. URL-encode special characters in the database credentials. Use Compose to build and start the stack.

```powershell
docker compose -f docker-compose.yml -f docker-compose.app.yml up --build -d
```

The gateway listens on loopback port 3000 by default. It limits request rates and body sizes and proxies the app and API through one origin. A one-shot service applies Alembic migrations before the backend starts. Compose reuses the base database volume and creates separate volumes for uploaded files and the embedding cache.

To save an evaluation in the Compose database, upload the sample PDF and run the operator command inside the backend service with the uploaded document UUID.

```powershell
docker compose -f docker-compose.yml -f docker-compose.app.yml exec backend python evaluate.py --document-id <uuid> --save
```

The existing document-scoping migration requires empty legacy chat tables. Legacy messages have no verified metadata and legacy sessions have no document association. Existing document rows keep their owners.

Place a TLS terminator in front of the gateway for remote access and set `AUTH_COOKIE_SECURE=true`. Keep the API and database ports private. Keep a single backend worker for the per-process provider quota. Back up PostgreSQL and the upload volume together, and supply secrets through the deployment environment. For a deliberately separate API origin, configure `CORS_ORIGINS` with an explicit JSON allowlist. The bundled browser app uses the same-origin proxy.

See the [architecture notes](docs/architecture.md) for component boundaries and the [project status](PROJECT_STATUS.md) for verification results and limitations.

## Security and limitations

The browser uses HTTP-only signed session cookies, and cookie-authenticated writes require a custom request header. Private API queries check account ownership. The gateway limits request bodies and request rates. See the [security and deployment notes](docs/security-and-deployment.md) for credential handling, residual risks and free-tier options.

Indexing is synchronous and targets text-based PDFs. Scanned PDFs require OCR before upload. Retrieval evaluation has four cases from one sample corpus. Real model runs depend on Groq availability and quota. Document removal retains data and requires dependent conversations to be removed first.

Future work includes background indexing and OCR, broader benchmark coverage, and server-side session revocation.

## Portfolio summary

Built and tested a full-stack document intelligence application with pgvector and PostgreSQL full-text retrieval, claim-level grounding, an independent fail-closed release guard, and a Next.js evidence workspace. Implemented tenant-scoped APIs, atomic chat persistence, reproducible evaluation and browser acceptance tests.
