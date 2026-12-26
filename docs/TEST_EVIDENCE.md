# Test evidence

All runs on 2026-12-27, on one Windows 11 machine, against PostgreSQL 17. There is no version control repository, so runs are not tied to a commit.

## E1 · Backend tests

```
pytest            164 passed, 3 skipped (the three live tests; see E2)
```

Real PostgreSQL; providers are labelled simulators or `httpx.MockTransport`.

## E2 · Live integrations

| Integration | Result |
|---|---|
| NVD 2.0 | **Verified.** Returned the Log4Shell record (re-run after the security fixes) |
| CISA KEV | **Verified.** Listed Log4Shell and not a made-up CVE (re-run after the security fixes) |
| Local model, Ollama `qwen2.5:7b-instruct` | **Verified.** Satisfied the investigator contract (run before the security fixes) |
| AbuseIPDB | **Blocked**: no key |
| VulnCheck KEV, NVD2, C2 | **Blocked**: no token |
| VirusTotal | **Blocked**: no key |
| Anthropic (Claude) | **Blocked**: no credentials |

## E3 · Dashboard in a real browser

Playwright in Microsoft Edge, against the standalone dashboard build, the API, the database and the worker, with simulated intelligence and model:

```
ok 1  pages need a sign-in and a wrong token is refused
ok 2  an analyst investigates, decides, verifies and replays a case
ok 3  a viewer can read everything but cannot decide or start a benchmark
ok 4  an admin runs the benchmark from the dashboard
ok 5  security headers are set and cross-site writes are refused
ok 6  the dashboard server refuses oversized request bodies
6 passed
```

Test 6 was run against the previous build first and failed there (expected 413, got 401). No console or CSP errors in tests 2 and 3. `npm run build` passes TypeScript checking.

## E4 · Benchmark

31 labelled alerts, 29 cases, simulated intelligence. Full reports are in `eval/reports/`.

| Measure | Simulated model |
|---|---|
| Ingestion success / investigations completed | 1.0 / 1.0 |
| Latency median / p95 | 60 ms / 119 ms on an idle machine; 120 / 374 ms while a local model was using the CPU |
| Provider calls / cache hit ratio | 22 / 0.143 |
| Quota breaches | 0 |
| Citations valid / invalid | 8 / 0 |
| Injected provider faults handled | 2 of 2 |
| Hash chains verified | 29 of 29 |
| Injection cases: flagged by detector / closed automatically | 4 of 5 / **1 of 5** |
| False escalation rate | 0.2 (one case caused by a provider quota limit) |
| False closure rate | **0.053** (one case, BM-24) |
| Cost | not measured |

A simulated model is a fixed rule table: these numbers describe the pipeline and policy, not model accuracy.

**Local model (`qwen2.5:7b-instruct`, CPU):** run in progress; not yet recorded.

## E5 · Migrations

`python -m app.db.migrate` on an empty database → `alembic downgrade base` → migrate again: all succeeded. `alembic check`: "No new upgrade operations detected". The downgrade removes the application tables; LangGraph's checkpoint tables are managed by LangGraph and remain.

## E6 · Containers

- `docker compose config --quiet` with a generated `.env`: exit 0.
- `docker compose up --build`: **not run.** `wsl --status` reports that WSL 2 is not supported on the current configuration (virtualisation unavailable), and the Docker engine does not start.

## E7 · Container-like layout without containers

- A new virtual environment from `requirements.lock` only, the backend files arranged as the Dockerfile arranges them, and the standalone dashboard build.
- The backend's health-check command succeeded and `/readyz` returned `{"status":"ready"}`.
- `eval/run_demo.py`: BM-01 closed; BM-07, BM-17 (merged), BM-12, BM-20, BM-14 awaiting approval; every chain verified.
- The "without Docker" steps in the README, followed from a clean copy with only the generated settings file: migrate, serve and demo succeeded.
- Every pinned package resolves to a binary wheel for Linux x86-64 (dry run), and `package-lock.json` includes the Linux musl binaries the frontend image needs.

This does not replace E6: nothing was executed on Linux.

## E8 · Logs

A test renders every log line produced while an alert is ingested and investigated and checks that it holds no API token, no guessed token and no marker from the alert. A search of the running server's logs for the tokens and database password found none.

## E9 · Security scans

| Scan | Result |
|---|---|
| `pip-audit` on `requirements.lock` | no known vulnerabilities |
| `npm audit` | 0 vulnerabilities |
| `bandit -ll` on `backend/app` | no findings at medium or above |
