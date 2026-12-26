# 12 · Test Strategy

| Layer | Tooling | Database | External services |
|---|---|---|---|
| Unit | pytest | none | none |
| Integration / security | pytest + HTTPX ASGI | real PostgreSQL | labelled simulators or `httpx.MockTransport` |
| Live provider | pytest, marker `live` | real | real; skipped and reported BLOCKED without credentials |
| End to end | Playwright | real | running stack in demo mode |

SQLite is not used: locking and constraints are what is being tested.

## Mandatory scenarios
TEST-001 valid ingest · 002 invalid rejected · 003 duplicate delivery · 004 IOC extraction · 005 provider success · 006 timeout · 007 429 · 008 5xx · 009 cache hit · 010 cache expiry · 011 concurrent quota · 012 schema validation · 013 fabricated evidence ID · 014 injection in User-Agent · 015 injection in command line · 016 skeptic challenge · 017 critical degradation · 018 auto-close eligible · 019 auto-close denied · 020 approval · 021 unauthorised approval · 022 verification · 023 tampering · 024 concurrent append · 025 replay · 026 frontend/backend · 027 six-alert demo.

## Benchmark method
`eval/sample_alerts.json` holds at least 25 alerts, each with an expected disposition (`auto_close` or `human_review`) fixed before running. The runner reports completion, latency median and p95, provider calls, cache hit ratio, quota breaches, citation validity, injection handling, 429 behaviour, chain verification, false auto-closes and false escalations, and cost.

With the simulated model this measures **pipeline and policy behaviour only**, not model accuracy. Live-model runs are reported separately.

## Rules
No test passes because an exception was swallowed. A failing test is fixed at the cause.
