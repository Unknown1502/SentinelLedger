# SentinelLedger

Alert triage for a security team that can show its work. Alerts come in, are enriched with threat intelligence under strict quota control, are judged by two model stages, and are closed automatically **only** when a deterministic policy gate (ordinary code, not a model) passes every one of thirteen checks. Everything else waits for a person. Each step is written to a per-case SHA-256 hash chain that can be verified and replayed.

Containment is **dry-run only**. Nothing in this repository executes an action against any system.

## Status

| Area | State |
|---|---|
| Backend, ledger, quota broker, policy gate, approvals, dashboard | Implemented, tested against PostgreSQL 17 |
| `docker compose up --build` | Verified on Linux by the [`verify` workflow](https://github.com/Unknown1502/SentinelLedger/actions/runs/52599211069), in demo mode. Not run on the development machine, which cannot run Docker |
| Hosted demonstration | https://sentinelledger.vercel.app (simulated intelligence and model answers; needs a token). The API is on a free plan and sleeps when idle: open https://sentinelledger-api.onrender.com/readyz and wait for `ready` before signing in. [Acceptance record](docs/DEPLOYED_ACCEPTANCE_REPORT.md) |
| Live providers | NVD, CISA KEV and a local Ollama model verified. AbuseIPDB, VulnCheck, VirusTotal and Claude are **not verified** (no credentials) |
| Benchmark with the simulated model | No injection case closes. One of five did before the closure rule was changed ([ADR-006](docs/adr/ADR-006-verified-clean-before-closure.md)); see [known limitations](docs/KNOWN_LIMITATIONS.md) |

Evidence for each claim is in [TEST_EVIDENCE](docs/TEST_EVIDENCE.md).

## How it works

```
alert -> validate, normalise, deduplicate -> triage (code) -> enrichment (code, via quota broker)
      -> investigator (model) -> skeptic (model) -> policy gate (code) -> closed, or approval queue
                              every step appended to the case's hash chain
```

## What may close automatically

Nothing, until you approve it. A rule is approved by listing, in the file named by `AUTOCLOSE_PROFILES`, every field it sends and the values each field may hold ([example](eval/autoclose_profiles.json), [ADR-006](docs/adr/ADR-006-verified-clean-before-closure.md)):

```json
{"profiles": [{"source": "generic", "rule_id": "bk-100", "fields": {
  "title": {"one_of": ["Nightly backup job finished"]}, "severity": {"one_of": ["low"]},
  "rule_id": {"one_of": ["bk-100"]}, "host": {"one_of": ["db-01"]}, "user": {"one_of": ["svc"]},
  "fields.exit_code": "integer", "fields.duration_s": "integer"}}]}
```

An alert with one extra field, one other value, or text where a number belongs goes to a person, whatever the models say. The case page shows which field did not match. Prefer `one_of`; a loose `pattern` lets text through. The demo setup approves the synthetic demo rules only.

Models get no tools, no credentials and no database access. A model can make the outcome stricter, never looser. With no model or provider configured the system still runs: it marks what is missing and sends cases to a person.

## Quick start with Docker

Needs Docker with Compose, and Python 3 on the host to generate secrets.

```sh
python scripts/make_env.py --demo     # writes .env: random secrets, simulated providers and model
docker compose up --build
```

The compose file runs the service as a restricted database role: a one-off `migrate` step creates it, and the service never receives the owner's password.

Open <http://localhost:3000> and sign in with a token from the `SENTINEL_API_TOKENS` line in `.env`. Each entry is `name:role:token`; paste only the part after the second colon. `adam` is admin, `ana` analyst, `vic` viewer.

Send the six demonstration alerts:

```sh
docker compose exec -e SENTINEL_TOKEN=<adam's token> api python /srv/eval/run_demo.py
```

## Quick start without Docker

Needs Python 3.12, Node.js 20.9 or newer, and PostgreSQL 16 or newer with an empty database.

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate      Linux, macOS: source .venv/bin/activate
pip install -r backend/requirements.lock
python scripts/make_env.py --demo --out backend/.env
```

In `backend/.env`, uncomment `DATABASE_URL` and point it at your database. Then:

```sh
cd backend
python -m app.db.migrate
python -m app.serve                   # http://127.0.0.1:8000
```

In a second terminal:

```sh
cd frontend
npm ci
npm run build
npm run start                         # http://localhost:3000
```

Run the demo from the repository root: set `SENTINEL_TOKEN` to the admin token, then `python eval/run_demo.py`.

## Using real providers and a real model

Run `python scripts/make_env.py` without `--demo`, then edit the file. [`.env.example`](.env.example) documents every setting.

| Service | Setting | Note |
|---|---|---|
| AbuseIPDB | `ABUSEIPDB_API_KEY` | Required before an external IP can auto-close |
| VulnCheck | `VULNCHECK_API_TOKEN` | Same, and adds CVE data |
| NVD | `NVD_API_KEY` (optional) | Works without a key at a lower limit |
| CISA KEV | none | Public feed |
| VirusTotal | `VIRUSTOTAL_API_KEY` and `VIRUSTOTAL_TERMS_ACKNOWLEDGED=true` | The public API may not be used commercially or in workflows that contribute no new files. Off by default |
| Claude | `LLM_PROVIDER=anthropic` | See below |
| Ollama, vLLM, Groq | `LLM_PROVIDER=openai_compatible`, `LLM_BASE_URL`, `INVESTIGATOR_MODEL` | From a container, the host is `host.docker.internal`. For a 7B model on CPU, set `LLM_TIMEOUT_SECONDS=300` |

For Claude, a container needs `ANTHROPIC_API_KEY` in `.env`. When running without Docker you can instead sign in once:

```sh
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

The default model is `claude-opus-5-6`, called with structured output, no tools and server-side refusal fallbacks enabled. It needs 30-day data retention on the account.

Alert content (with recognised secrets redacted) goes to the model you configure. Public indicators go to the intelligence providers. Private and reserved addresses are never sent out.

## Sending alerts

```sh
curl -X POST http://127.0.0.1:8000/api/v1/ingest \
  -H "Authorization: Bearer <ingest token>" -H "Content-Type: application/json" \
  -d '{"source":"generic","alert":{"timestamp":"2026-12-27T10:00:00Z","title":"SSH brute force","severity":"high","host":"web-1","fields":{"src_ip":"185.220.101.5"}}}'
```

`source` is `wazuh`, `sigma` or `generic`. The API is described in [docs/06](docs/06_API_SPECIFICATION.md) and served as OpenAPI at `/openapi.json`.

## Tests and benchmark

Backend tests need a PostgreSQL database they are free to wipe:

```sh
pip install -r backend/requirements-dev.lock
cd backend
export TEST_DATABASE_URL=postgresql+asyncpg://USER:PASSWORD@127.0.0.1:5432/sentinel_test
pytest                  # LIVE_TESTS=1 pytest tests/live  also calls NVD, CISA KEV and Ollama
```

Browser tests run against a demo-mode stack that is already up:

```sh
cd frontend
E2E_ADMIN_TOKEN=... E2E_ANALYST_TOKEN=... E2E_VIEWER_TOKEN=... E2E_CHANNEL=chrome npm run test:e2e
```

Benchmark: 31 labelled alerts through the real pipeline with simulated threat intelligence.

```sh
APP_ENV=demo python eval/run_benchmark.py --database-url <url>                    # simulated model
APP_ENV=demo python eval/run_benchmark.py --database-url <url> --llm configured   # your model
```

Reports land in `eval/reports/`. A simulated-model run measures the pipeline and policy, not model accuracy.

## Before using this for real

- Put a TLS reverse proxy in front of the dashboard and API. It must pass the original `Host` header, add HSTS, and limit request size and connection rate.
- Keep secrets in a secret manager, and rotate the API tokens. Tokens are shared per name; there is no per-user sign-in, and revoking one means restarting the API.
- Give the application a database role that does not own the tables, so it cannot drop the append-only triggers: `deploy/provision_db.py` creates one.
- Ship logs off the host. Each new ledger head hash is logged, which is the only external copy of the chain.
- Pin the base images by digest, back up the database and set a retention period.
- Run one API instance. Rate limits are held in memory.

Read [known limitations](docs/KNOWN_LIMITATIONS.md) and the [threat model](docs/08_SECURITY_THREAT_MODEL.md) first.

## Third-party components

All installed from public registries at the versions in `backend/requirements.lock` and `frontend/package-lock.json`. No third-party source code is copied into this repository. Every package and its licence: [THIRD_PARTY_NOTICES](THIRD_PARTY_NOTICES.md). Project history: [PROVENANCE](PROVENANCE.md).

- Backend: FastAPI, Uvicorn, Pydantic, SQLAlchemy, asyncpg, psycopg, Alembic, HTTPX, LangGraph and its PostgreSQL checkpointer, the Anthropic SDK
- Frontend: Next.js, React, TypeScript, Tailwind CSS, TanStack Table, Lucide
- Testing: pytest, pytest-asyncio, Playwright
- Infrastructure: PostgreSQL, and the official `python`, `node` and `postgres` container images
- Data: AbuseIPDB, VulnCheck, NIST NVD, CISA KEV, VirusTotal. This product uses data from the NVD API but is not endorsed or certified by the NVD.

The code and documents were written with AI assistance (Claude Code).

## Documents

[Specifications 00–15 and decision records](docs/) · [implementation status](docs/IMPLEMENTATION_STATUS.md) · [traceability](docs/TRACEABILITY_MATRIX.md) · [test evidence](docs/TEST_EVIDENCE.md) · [known limitations](docs/KNOWN_LIMITATIONS.md)

## License

[Apache License 2.0](LICENSE). Dependencies keep their own licences, listed in [THIRD_PARTY_NOTICES](THIRD_PARTY_NOTICES.md).
