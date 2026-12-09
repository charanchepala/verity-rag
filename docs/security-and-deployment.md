# Security and deployment

## Review findings

| Area | Existing or verified control | Residual risk |
| --- | --- | --- |
| Passwords | Salted scrypt and a process-local concurrency limit | Deploy the login route behind the gateway's rate limit. Account recovery and MFA are future work. |
| Sessions | Signed credentials expire, account activity is checked, and the browser cookie is HTTP-only and SameSite=Lax | Logout clears the browser cookie. A copied token remains usable until expiration or signing-key rotation. |
| Browser security | Cookie-authenticated writes require the custom header. Credentialed CORS requires explicit origins. Markdown skips raw HTML and assistant links are restricted to released citations. | Keep trusted origins narrow and configure TLS with `AUTH_COOKIE_SECURE=true` for remote access. |
| Ownership and SQL | ORM-bound queries check account and document IDs. Foreign keys and row locks enforce chat dependencies. | Protect database access and use separate credentials for administration. |
| Uploads | PDF header, file size and page limits, exclusive generated storage names, early declared-body check, and two concurrent indexing slots per process | The gateway enforces encoded-body limits for streamed requests. PDF extraction still runs synchronously in-process. Resource-heavy PDFs and malicious parser input remain risks. |
| Grounding | Citation validation, claim-level checks and a separate release guard control release. The adapter validates the final answer and metadata before committing. | Relevant-looking or adversarial text can still mislead a verifier. Evidence-backed release does not prove factual accuracy or immunity to prompt injection. |
| Provider and errors | Groq retries are disabled, calls have a process-local budget, and public errors use sanitized messages | Provider quotas and outages can block requests. Keep upstream credentials, logs, traces and private PDFs outside source control. |

## Hosting within a zero-cost budget

- **Local Compose on the existing machine** preserves database, PDF and model-cache volumes and is the verified default for a portfolio demo. Availability depends on the machine being on. The gateway binds to loopback.
- **Neon Free** can supply PostgreSQL with pgvector for a future hosted demo. Its quotas and scale-to-zero affect storage and cold starts. This database option does not replace the application's upload volume. [Neon Free plan](https://neon.com/blog/neon-free-plan-1-gb-per-project)
- **Render Free** can run a disposable container demo if cold starts and its resource limits are acceptable. Its free web-service filesystem is ephemeral, so retaining private uploads needs separate durable storage. Review suspension and bandwidth policies before use. [Render free-service limits](https://render.com/docs/free)

Keep production API and database ports private, back up PostgreSQL and PDFs together, set environment secrets out of band, and use a TLS front end. The supplied configuration uses one API worker for the in-process budgets.

The dependency review distinguishes the legacy development environment from the deployable image. The release declares a patched FileLock minimum, and the unused Ragas and Datasets requirements were removed. Recreate older development environments to drop unused transitive packages left behind by previous installs. Audit results represent the packages resolved during the release checks.
