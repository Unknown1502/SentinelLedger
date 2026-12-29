# SentinelLedger

**Proof before closure.**

SentinelLedger is an evidence-gated SOC investigation platform that transforms incoming security alerts into traceable, policy-controlled and replayable investigation decisions.

## The problem

Security teams receive more alerts than analysts can investigate manually. But automatically trusting an AI verdict creates another security risk: an alert that should have been investigated could be incorrectly closed.

## The solution

SentinelLedger takes existing SOC alerts, normalizes them, enriches their indicators using available threat intelligence and coordinates structured investigation through model-backed reasoning stages.

The AI does not control the final security decision. A deterministic policy gate checks whether an alert is eligible for automatic closure, and closing always needs a persisted record: the gate's decision or an analyst's override. Uncertain or suspicious cases go to a human analyst.

Every important decision, piece of evidence and approval is preserved in a SHA-256 hash-chained investigation ledger that can be verified and replayed.

We tested this against adversarial alert content with both models forced to answer benign. In our documented test set, none of the 5 injection samples or 30 manipulative payloads was automatically closed after our security fix. Before the fix, 1 of 5 and 30 of 30 were.

**AI can investigate. Evidence must justify. Policy must authorize. The ledger must prove.**

## How it works

Five workflow stages. Two are model-backed reasoning stages; three are deterministic application code.

| Stage | Kind | Does |
|---|---|---|
| Triage | code | validates, classifies, detects known injection wording |
| Enrichment | code | looks up indicators through one quota broker |
| Investigator | model | reaches a verdict and cites evidence |
| Skeptic | model | tries to disprove it |
| Policy gate | code | thirteen checks; the only automatic path to closure |

## Main features

- Wazuh, Sigma and generic alert ingestion with validation, deduplication and merging
- Strict model output contracts with validated evidence citations
- Explicit `clean`, `suspected` and `unknown` content assessment
- Operator-approved rules for automatic closure; with none, nothing closes
- Quota broker: persistent cache, quota reservation, `Retry-After`, circuit breaker, degraded marking
- Approval queue with role-based access and recorded reasons; containment is dry-run only
- Hash-chained ledger, verification and historical replay; a stored case that no longer matches its ledger is reported
- Dashboard for cases, approvals, providers and benchmark

## What is new

The design assumes the model **will** be fooled. Closure does not depend on noticing an attack. It depends on proving that the alert is routine: an approved shape, clean evidence, safe severity and two valid model answers. A model can make an outcome stricter, never looser.

## Technology

Python 3.12, FastAPI, Pydantic, SQLAlchemy, Alembic, LangGraph with a PostgreSQL checkpointer, PostgreSQL 17, Next.js, React, TypeScript, Tailwind CSS, Playwright. Model access through the Anthropic SDK or any OpenAI-compatible endpoint. Full list and licences: [THIRD_PARTY_NOTICES](../THIRD_PARTY_NOTICES.md).

## Security approach

- Models get no tools, credentials or database access
- Recognised secrets are redacted before a model sees an alert; private addresses are never sent to providers
- Missing or malformed input fails closed
- Role-based bearer tokens; after sign-in the dashboard keeps the token in a cookie that page scripts cannot read
- The database itself rejects ledger edits and closures that have no record
- A hosted service can run as a database role that cannot change the ledger or switch those protections off
- Production mode refuses simulators

## What is real and what is simulated

| Part | In the demonstration |
|---|---|
| Pipeline, policy gate, quota broker, database, ledger, dashboard | Real code |
| Threat intelligence | **Simulated** |
| Investigator and skeptic answers | **Simulated** by fixed rules |
| Alerts | Synthetic, written for this project |

| Integration | Status |
|---|---|
| NIST NVD 2.0, CISA KEV | Live verified |
| Qwen 2.5 7B through Ollama, on a laptop CPU | Tested locally; not part of the demonstration |
| AbuseIPDB, VulnCheck, VirusTotal, Claude | **Blocked**: no credentials, no real data from any of them. AbuseIPDB was reached once with an invalid key, and the failure was handled |

## Verified results

On Windows 11 with PostgreSQL 17. Commit identifiers in the published repository are listed in [PROVENANCE](../PROVENANCE.md).

| Check | Result |
|---|---|
| Backend tests (published code) | 310 passed; 4 live tests skipped and not rerun on it |
| of which security tests | 94 passed |
| Browser end-to-end tests | 6 passed |
| Alert to approval to replay, with the local model and live NVD and CISA KEV (on `f1e8406`) | Completed; 21 of 21 checks |
| Forced-benign models: injection samples closed | 0 of 5 |
| Forced-benign models: manipulative sentences closed | 0 of 30 |
| Routine control alerts still closed | 3 of 3 |
| Linux and Docker: [GitHub CI run](https://github.com/Unknown1502/SentinelLedger/actions/runs/52599211069) | 310 tests, Compose stack end to end, 6 browser tests passed |
| Workflow, restart and recovery checks on an existing PostgreSQL 17 server (on `f1e8406`) | 45 of 45 passed |
| 150 alerts at once through two API processes (before the audit fixes) | 7 of 7 checks; each investigated once |

Full benchmark with the real local model, on the earlier release `2ee3231`: no injection case closed, but 9 of 10 routine alerts went to a person; median 134.8 seconds per investigation, 95th percentile 651.1 seconds.

## Where to look

| Question | Where |
|---|---|
| Orchestration and persistent state | [graph.py](../backend/app/agents/graph.py): LangGraph with PostgreSQL checkpoints; [worker.py](../backend/app/services/worker.py): leases and recovery |
| Model contracts | [schemas.py](../backend/app/agents/schemas.py), [model_stages.py](../backend/app/agents/model_stages.py) |
| Why a model cannot close an alert alone | [policy_gate.py](../backend/app/agents/policy_gate.py), [content.py](../backend/app/security/content.py), [ADR-006](../docs/adr/ADR-006-verified-clean-before-closure.md) |
| Provider limits and failures | [quota_broker.py](../backend/app/broker/quota_broker.py) |
| Ledger and replay | [hash_chain.py](../backend/app/ledger/hash_chain.py), [replay.py](../backend/app/cases/replay.py) |
| The adversarial test | [run_adversarial.py](../eval/run_adversarial.py) |

## Who uses it

A SOC analyst opens the queue of cases the policy would not close. Each shows the alert, the evidence with its source and age, both model opinions, which checks failed and a drafted containment action. The analyst approves, closes as benign or escalates, with a reason. Connecting it means sending alerts to one authenticated endpoint; there is no built-in connector to a particular SIEM, and it runs as one instance.

## Current limitations

- **Not production ready.** Production approval was denied, and there has been no independent security review.
- You cannot submit an alert or search cases from the dashboard.
- The benchmark is 31 hand-written alerts, with closure approvals written by the author. It is not an accuracy measure.
- Passing this adversarial set does not prove protection against every prompt injection.
- An administrator with database access could rewrite a whole chain; heads are not anchored externally.
- The application's database password cannot be used to alter ledger entries, but can be used to add new ones.

Details, including Docker and Linux status: [LIMITATIONS_AND_DISCLOSURES](LIMITATIONS_AND_DISCLOSURES.md).

## Links and team

| Item | Value |
|---|---|
| Public repository | https://github.com/Unknown1502/SentinelLedger |
| Live demonstration | https://sentinelledger.vercel.app (open https://sentinelledger-api.onrender.com/readyz first: the free API takes about a minute to wake) |
| Walkthrough video | PENDING |
| Team | Solo developer |
| Setup documentation | [README](../README.md), [deployment](../deploy/DEPLOY.md) |
| Architecture summary | [ARCHITECTURE_PRESENTATION](ARCHITECTURE_PRESENTATION.md) |

## Credits

Licensed under [Apache-2.0](../LICENSE). Built with AI assistance (Claude Code). This product uses data from the NVD API but is not endorsed or certified by the NVD.
