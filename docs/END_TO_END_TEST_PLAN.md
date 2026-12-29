# End-to-end acceptance test plan

Written 29 December 2026, before execution. Results go to [END_TO_END_ACCEPTANCE_REPORT](END_TO_END_ACCEPTANCE_REPORT.md), artefacts to `docs/acceptance/`.

**Independence:** the auditor is the same AI assistant that wrote the application, its tests and the earlier security review. This is a second, adversarial pass by the author, **not an independent audit**.

## Baseline

Application code: commit `c61a3e0` (no change to `backend/app`, `frontend/src` or migrations since `2ee3231`). Deployment scripts and documents are not yet committed. Testing uses a fresh clone of the publication copy, after confirming its application files are identical to the baseline. No application code is changed until the initial findings are written down.

## Environment

Windows 11, PostgreSQL 17 (new, throwaway cluster on port 55433), Python 3.12 and Node from a clean install, Microsoft Edge driven by Playwright, Ollama `qwen2.5:7b`. The user's PostgreSQL on port 5432 is not touched. Docker cannot run on this machine.

## Stack configurations

| Name | Database role | Intelligence | Model | Used for |
|---|---|---|---|---|
| A, as documented | owner, not superuser | simulated | simulated | README install, dashboard scenarios |
| B, hardened | restricted `sentinel_app` | simulated | simulated | authorisation, tamper, concurrency, restarts |
| C, real | restricted | live NVD and CISA KEV, no paid keys | Qwen 7B | real investigation, missing credentials, mid-run kill |

Provider and model faults are injected at the network boundary (a local fake model server; a launcher that answers provider requests with faults). Those results are labelled **injected**, never live.

## Cases

| Phase | What is run | Pass means |
|---|---|---|
| 1 | Clean install, migrate, start API, worker, dashboard, model | Each service answers, and an alert goes all the way through |
| 2A-B | Browser: sign in, find case, read every panel, approve, override, escalate, ledger, verify, replay | UI matches database rows after each step |
| 2C | BM-24 through the running stack (simulated and Qwen); 5 injection samples and 30 sentences with both models forced benign | No closure; decision and reason persisted |
| 2D | Missing and invalid provider keys | Degraded and visible, nothing invented, no closure |
| 2E | Repeated, concurrent and near-duplicate deliveries, differences past 300 characters | No duplicate cases or sequence numbers |
| 2F, 3 | Read-only SQL; app-role tamper; owner and superuser forced edit; independent hash recomputation; restarts | Tamper detected, replay refused, data survives |
| 4 | 15 concurrency and failure cases | State stays consistent and visible |
| 5 | Every page and control; empty, loading, error, degraded states | Actions hit the API; no invented success or metrics |
| 6 | Each integration, stage by stage | Matrix filled from observed calls |
| 7 | Authentication, roles, CSRF, CORS, limits, redaction, injection, SSRF, sessions | Each attack refused |
| 8 | Docker, Linux CI | BLOCKED unless actually run |

Existing automated suites are run from the clean clone and reported separately; their counts do not decide any workflow verdict.
