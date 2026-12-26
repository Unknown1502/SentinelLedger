# 03 · Non-Functional and Security Requirements

| ID | Requirement | Verification |
|---|---|---|
| NFR-001 | Ingestion responds without waiting for investigation | integration test |
| NFR-002 | All durable state lives in PostgreSQL; a restart loses no accepted alert | restart/resume test |
| NFR-003 | External calls have an 8 s timeout and at most 2 retries | unit test |
| NFR-004 | Structured JSON logs with request, case and run IDs; no secrets or raw payloads | security test |
| NFR-005 | Schema changes only through Alembic migrations | review + clean-setup run |
| NFR-006 | Dependencies pinned by lock file | repository |
| NFR-007 | One documented command starts the stack | deployment check |
| NFR-008 | List endpoints are paginated (max 100) | API test |

| ID | Security requirement |
|---|---|
| SEC-001 | Every `/api/v1` endpoint requires a bearer token; only `/healthz` and `/readyz` are public |
| SEC-002 | Roles: `ingest` < none of the read roles; `viewer` reads; `analyst` decides; `admin` also runs benchmarks |
| SEC-003 | Tokens come from the environment, are at least 32 characters, compared in constant time; weak or placeholder tokens stop startup |
| SEC-004 | Alert content is untrusted: size, depth and length limits; control characters removed |
| SEC-005 | Models have no tools, no credentials, no network or database access |
| SEC-006 | No model output can change policy, approval state or quota state |
| SEC-007 | Secrets in alert fields are redacted before reaching a model |
| SEC-008 | Provider base URLs are fixed in code; redirects are not followed; response size is capped |
| SEC-009 | The ledger is append-only for the application (database trigger) |
| SEC-010 | Simulators and failure switches cannot be enabled when `APP_ENV=production` |
| SEC-011 | The browser never holds the API token in script-readable storage |
| SEC-012 | API requests are rate limited per token |
| SEC-013 | Private, loopback and reserved addresses are never sent to external providers |
