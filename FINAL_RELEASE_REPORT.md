# VerityRAG final release report

## Repository rectification

The repository root is `D:/Projects/verity-rag`. The local branch `main` tracks `origin/main` at the expected GitHub remote. Both committed trees and the index have zero `frontend/` paths. GitHub's advertised `main`, checked directly with `git ls-remote`, points to the same `73db4da` commit. That commit predates the untracked frontend and full-stack changes. This is the reason GitHub has no frontend.

The source lives in `frontend/app/`, `frontend/components/` and `frontend/lib/`. The manifest, lockfile, browser tests and configuration live alongside them. The application is a real Next.js App Router implementation with FastAPI integration. The source roots contain no nested Git marker or gitlink, and the repository has no registered submodule. There was no need to move source or change branch configuration.

```text
.github/workflows/  continuous integration
backend/            FastAPI, migrations, retrieval, verification, benchmarks and Python tests
frontend/           Next.js routes, UI, API client, package lock and Playwright
deploy/             Nginx
docs/               architecture, security, portfolio images and release manifest
docker-compose*.yml database and full-stack configuration
```

## Implementation audit

| Component | State | Evidence |
| --- | --- | --- |
| PDF ingestion, chunking and embeddings | Complete and verified | Text-based PDF parser, page-aware chunker, FastEmbed and PostgreSQL integration |
| pgvector, sparse search and RRF | Complete and verified | Dense and full-text SQL search, RRF merge, curated retrieval benchmark |
| Generation, citations and grounding | Complete and verified | Groq, citation validators, deterministic and semantic claim checks, pipeline release guard |
| Metadata adapter and atomic chat writes | Complete and verified | Four release outcomes, validation against request and citations, sequence locking and pair commit |
| Auth, ownership and workspace APIs | Complete and verified | Signed cookies and bearer tokens, account-scoped queries, dependency-aware retained removal and per-account statistics |
| Frontend | Complete and verified for the supported workflow | Public routes, authenticated workspace, evidence, evaluation, settings and Playwright workflow |
| Evaluation | Complete and verified for the bundled corpus | Measured precision, recall, MRR, required evidence and optional generation checks. Operator saves a run per owned document. |
| Deployment | Complete and verified for the local topology | Dockerfiles, Compose, Alembic, persistent volume configuration, health probes and isolated Nginx smoke. |

The verification and release policy was preserved. The release work bounded concurrent indexing, moved embeddings ahead of database writes, and rejected declared oversized uploads before multipart parsing. Nginx API locations now inherit server security headers, while FastAPI sets private response cache policies. The browser checks start from the landing page, exercise the production build and capture current screenshots. The workspace navigation and conversation list stay in view when desktop histories scroll, and inline citations have a distinct focusable treatment.

The legacy exploratory scripts and old evaluation result model remain available for compatibility. The release uses the current workspace routes and benchmark-run table. Unused Ragas and Datasets declarations were removed from the development requirements. Browser mocks live in the explicitly invoked test runner, and production requests use FastAPI.

## Testing, security and evaluation

See [project status](PROJECT_STATUS.md) for execution results and [security and deployment](docs/security-and-deployment.md) for residual risks. The four-question retrieval dataset and three-case optional generation benchmark are curated for one sample PDF. Reported retrieval timings are local wall-clock measurements with PostgreSQL and the model cache on this machine. Browser live smoke covers two questions and is a separate acceptance check.

| Release check | Result |
| --- | --- |
| Python compilation and application import | Passed, including OpenAPI route construction |
| Phase 8 offline retry | 27/27 suites and 1,068/1,068 cases passed |
| Fresh PostgreSQL migration and focused regressions | 138 passed against a disposable pgvector database |
| Standalone database and contract suites | Constraints 27/27, session repository 32/32, message repository 40/40, chat service 30/30, verification contract 39/39, response schemas 31/31 |
| Final upload and browser-session API integration | 2 passed, covering malformed and oversized PDFs, page and concurrency limits, HTTP-only cookies, document dependencies and ownership |
| Frontend local checks | TypeScript, ESLint and production build passed |
| Browser acceptance, mocked model | Passed against the built app, real API and PostgreSQL |
| Browser acceptance, live Groq | Passed with two questions paced 65 seconds apart. The supported answer released a citation to pages 4–5, and the unsupported question returned the canonical insufficient-context response with no sources. Reload, account isolation, removal, light and dark themes, and mobile layout passed. |
| Compose interpolation and Nginx syntax | Passed |
| Backend and frontend image builds | Passed for the release candidate. The later local source hardening is exercised in the isolated runtime smoke. |
| Isolated Docker gateway smoke | Passed fresh Alembic migrations, pgvector readiness, model warm-up, Next.js, Nginx, browser-cookie registration and authenticated dashboard access. The test mounted final backend source over the audited image, which already contains FileLock 4.4.1. The original database volume stayed untouched. |

An initial Phase 8 attempt stopped on the per-suite timeout during parallel release builds. The release retry in the table completed successfully. GitHub-hosted CI is configured, with its run pending the approved push. Exploratory and live test scripts outside the listed acceptance suites were left outside this release run.

The release reran the retrieval-only benchmark at top-3. It measured 0.50 mean precision, 1.00 mean recall, 1.00 mean reciprocal rank and required-evidence retrieval for 4/4 questions. Mean elapsed retrieval was 2.22 s while other release tasks were active. The older 95 ms retrieval-only mean and 42 ms warm profile in `PROJECT_STATUS.md` used different execution conditions. These results measure this sample corpus only.

The npm lockfile audit and the resolved backend container runtime audit reported no known vulnerabilities. The older Windows development environment contained advisories in FileLock, DiskCache 5.6.3 and LangChain OpenAI 1.1.9. FileLock was upgraded from 4.2.12 to 4.4.1 and the release specifies a minimum of 4.3. The other packages came through unused Ragas dependencies and are absent from the deployable image. An existing environment can still contain those packages until recreated. The secret pattern scan found no matched provider keys, credential-bearing non-example DSNs or private key markers in the candidate scan and the three reachable commits. This is a pattern scan, and screenshots and fixtures were reviewed separately.

Text PDFs are indexed synchronously. Scans need OCR, and the current benchmark is small. Groq limits may lead to safe failures. Removal hides owned documents and retains files and indexed data. The existing document-scoping migration requires empty legacy chat tables. Public deployment requires TLS, private API and database access, and operator-managed signing and database secrets.

The [desktop](docs/workspace.png) and [mobile](docs/workspace-mobile.png) screenshots were captured from the live browser acceptance run with the test account identity hidden. The local services are running on the URLs below. I recommend the proposed portfolio release after reviewing the staging manifest and approving the three commits and normal push.

## Local startup and access

The existing root and backend environment files can be reused. The examples describe required variables. From the repository root, use Docker for PostgreSQL and separate terminals for the API and app.

```powershell
docker compose up -d db
if (!(Test-Path .venv\Scripts\python.exe)) { python -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
if (!(Test-Path backend\.env)) { Copy-Item backend\.env.example backend\.env }
Set-Location backend
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```powershell
Set-Location D:\Projects\verity-rag\frontend
npm ci
npm run build
npm run start -- --hostname 127.0.0.1 --port 3000
```

- Frontend and workspace at [127.0.0.1:3000](http://127.0.0.1:3000).
- API at [127.0.0.1:8000](http://127.0.0.1:8000), [OpenAPI](http://127.0.0.1:8000/docs) and [database health](http://127.0.0.1:8000/health/database).
- Follow the [Docker setup](README.md#container-deployment) for the single-origin stack. Use a different gateway port when the local Next.js server already owns port 3000.

## Exact release paths and approval

[The staging manifest](docs/release-files.txt) records all 88 reviewed release paths. The two tracked public PDF fixtures are retained. Existing tracked files outside the manifest stay in history. The repository owner approved committing and pushing to `origin/main`. The commands below record the reviewed release procedure.

Excluded from staging and publication are the root and backend `.env`, `.venv/`, `backend/uploads/`, all private PDFs except the named fixtures, logs, database dumps and backups, private keys, Python caches, `frontend/node_modules/`, `frontend/.next/`, `frontend/.next-e2e/`, `frontend/.npm-cache/`, `frontend/next-env.d.ts`, TypeScript build info, browser reports and traces. See `.gitignore` and the Docker context ignore files for the exact patterns.

The proposed commits are `feat(backend): ship verified workspace APIs`, `feat(frontend): add evidence workspace and browser tests`, and `docs(release): add deployment, CI, and portfolio documentation`. After explicit release approval, start on a clean index and run these PowerShell commands from the repository root. Review the staged path set and diff before each commit.

```powershell
git switch main
git fetch origin
git status --short
git rev-list --left-right --count origin/main...HEAD
# Confirm the index is empty and remote main still points to the reviewed base.
if (git diff --cached --name-only) { throw 'The index contains unrelated changes.' }
if ((git rev-parse HEAD) -ne (git rev-parse origin/main)) { throw 'Review the changed remote first.' }
$messages = [ordered]@{
  backend = 'feat(backend): ship verified workspace APIs'
  frontend = 'feat(frontend): add evidence workspace and browser tests'
  release = 'docs(release): add deployment, CI, and portfolio documentation'
}
foreach ($group in $messages.Keys) {
  $paths = @(Get-Content docs/release-files.txt | Where-Object { $_.StartsWith("$group|") } |
    ForEach-Object { $_.Substring($group.Length + 1) })
  if (!$paths.Count) { throw "Missing staging group $group." }
  git add -- $paths
  if ($LASTEXITCODE -ne 0) { throw "Staging failed for $group." }
  git diff --cached --check
  if ($LASTEXITCODE -ne 0) { throw "Resolve staged whitespace issues in $group." }
  git diff --cached --stat
  git diff --cached --name-status
  git commit -m $messages[$group]
  if ($LASTEXITCODE -ne 0) { throw "Commit failed for $group." }
}
git push origin main
if ($LASTEXITCODE -ne 0) { throw 'Push failed.' }
git fetch origin
git rev-list --left-right --count origin/main...HEAD
git ls-tree -r --name-only origin/main -- frontend backend deploy docs .github README.md
```

## Resume summary

Built VerityRAG, a full-stack PDF knowledge assistant combining PostgreSQL hybrid retrieval, citation and claim verification, fail-closed release, and a Next.js workspace for reviewing evidence. Delivered account isolation, atomic chat persistence, reproducible evaluation and browser coverage for supported and unsupported questions.
