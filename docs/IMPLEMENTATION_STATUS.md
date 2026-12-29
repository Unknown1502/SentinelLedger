# Implementation status

Last updated 2026-12-29. Evidence IDs refer to [TEST_EVIDENCE](TEST_EVIDENCE.md).

**Overall:** the application is built and tested outside containers, and works end to end on one Windows machine (classified an integrated local demo). Release code is commit `f1e8406`: 299 backend tests passed (4 live tests skipped) and 6 browser tests passed (E17). It is **not** fully accepted: four live integrations are unverified. AC-11 was met in CI on 30 December (E21); the development machine still cannot run Docker. AC-06, not met at first delivery, is met since `2ee3231` for approved rules. See [KNOWN_LIMITATIONS](KNOWN_LIMITATIONS.md).

| Phase | Deliverable | State |
|---|---|---|
| 0 | Reconnaissance | Done |
| 1 | Specifications and review | Done |
| 2 | Database | Done |
| 3 | Core backend | Done |
| 4 | Quota broker | Done; 4 live providers blocked |
| 5 | Ledger | Done |
| 6 | Agents and policy gate | Done |
| 7 | Approvals | Done |
| 8 | Dashboard | Done |
| 9 | Evaluation | Done; AC-06 met after the remediation (was not met at first delivery) |
| 10 | Deployment | **Demonstration hosted on free plans; containers verified in CI** |
| 11 | Security audit | Done as a self-review, **not independent** |
| 12 | Final acceptance | Done for everything runnable here |

## Phase 0 · Reconnaissance

- **Found:** an empty project apart from the idea document. Windows 11; Python 3.12; Node 26; PostgreSQL 17 installed locally; Ollama with `qwen2.5:7b-instruct`; Docker Desktop installed but its engine cannot start; no provider or model API keys.
- **Blockers found later:** Docker (Phase 10), credentials (Phase 4).

## Phase 1 · Specifications

- **Files:** `docs/00`–`15`, `docs/adr/`, `docs/ARCHITECTURE_REVIEW.md`.
- **Results:** internal review resolved before code was written. Specifications 06, 07, 08, 10, 13 and ADR-001 were later brought in line with the implementation.

## Phase 2 · Database

- **Files:** `backend/app/db/`, `backend/alembic/`.
- **Requirements:** NFR-002, NFR-005, SEC-009.
- **Results:** E5.
- **Defect fixed:** the settings had a default database address with a guessed password; one migration command tried it against a local PostgreSQL server, the connection was refused and nothing changed. There is now no default.

## Phase 3 · Core backend

- **Files:** `backend/app/api/`, `services/ingestion.py`, `adapters.py`, `ioc.py`, `security/`, `config.py`, `main.py`, `serve.py`.
- **Requirements:** FR-001–005, NFR-001, NFR-008, SEC-001–004, SEC-012. TEST-001–004.
- **Results:** E1.

## Phase 4 · Quota broker

- **Files:** `backend/app/broker/`.
- **Requirements:** FR-007–010, FR-020, SEC-008. TEST-005–011.
- **Results:** E1, E2.
- **Change:** VirusTotal is consulted for an IP only when another source flags it or cannot answer.
- **Blocked:** live AbuseIPDB, VulnCheck and VirusTotal (no keys).

## Phase 5 · Ledger

- **Files:** `backend/app/ledger/`, `cases/replay.py`.
- **Requirements:** FR-015–017. TEST-022–025.
- **Results:** E1.
- **Security:** detects edits without database-administrator rights only.

## Phase 6 · Agents and policy gate

- **Files:** `backend/app/agents/`, `services/llm.py`, `worker.py`.
- **Requirements:** FR-006, FR-011–014, FR-023, FR-024, SEC-005–007, SEC-013. TEST-012–019.
- **Results:** E1, E2.
- **Blocked:** live Claude calls (no key). The request shape is tested against a faked transport.

## Phase 7 · Approvals

- **Files:** `backend/app/cases/approvals.py`, `agents/containment.py`.
- **Requirements:** FR-018, FR-019. TEST-020, TEST-021.
- **Results:** E1, E3. Containment is text only; nothing is executed.

## Phase 8 · Dashboard

- **Files:** `frontend/`.
- **Requirements:** FR-022, SEC-011. TEST-026.
- **Results:** E3. All seven pages exist. The Settings page is read-only.

## Phase 9 · Evaluation

- **Files:** `eval/`, `backend/app/services/benchmark.py`.
- **Requirements:** FR-021. TEST-027.
- **Results:** E4.
- **Defect, open at first delivery and closed by `2ee3231`:** BM-24 closed automatically with the simulated model (AC-06).

## Phase 10 · Deployment

- **Files:** `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`, `.env.example`, `scripts/make_env.py`, `README.md`.
- **Results:** E6, E7.
- **Blocked:** `docker compose up --build`. `wsl --status` reports that virtualisation is unavailable; system settings were not changed. To unblock: enable virtualisation in the BIOS and the Windows "Virtual Machine Platform" feature, or run the command on another machine.

## Phase 11 · Security audit

The review was done by the same AI assistant that wrote the code. **It is not the independent audit the build directive asked for.** No source code was sent to a third-party auditor, because that was not authorised.

Each finding was reproduced by a failing test before it was fixed, except where noted.

| # | Severity | Finding | State |
|---|---|---|---|
| S-1 | Medium | Redaction patterns took about 0.5 s on one crafted 8 KB string, on the event loop; a full-size alert could stall the service for seconds | Fixed |
| S-2 | High | A password inside a URL became part of an indicator: stored in the ledger, shown to viewers and eligible to be sent to VirusTotal | Fixed |
| S-3 | Medium | The dashboard server buffered sign-in bodies of any size before checking them, without authentication | Fixed |
| S-4 | Low | A decision reason could contain characters PostgreSQL cannot store | Fixed |
| S-5 | Test quality | The benchmark browser test could pass on an earlier run's results | Fixed |
| S-6 | Medium | The compose file connects the application as the database superuser | Fixed 2026-12-29 (E19); not run in containers |
| S-7 | Low | The dashboard cookie holds the long-lived API token | **Open**, documented |
| S-8 | Low | Base images are not pinned by digest | **Open**, documented |

No finding from the dependency or static scans (E9).

## Phase 12 · Acceptance

Criteria and their state are in the [traceability matrix](TRACEABILITY_MATRIX.md).

**Next, in order (as written 2026-12-27):** run the compose stack on a machine that can; add provider and model keys and run each live integration; decide what to do about AC-06; get an independent security review. AC-06 has since been addressed (below); the rest is still open.

## Release acceptance and remediation · 2026-12-27

| Priority | State | Evidence |
|---|---|---|
| 1 Prompt-injection false closure | Fixed: closure now needs verified content (ADR-006) | E11, E12 |
| 2 BM-24 | Same defect as priority 1; fixed with it | E11 |
| 3 Policy gate audit | Done: two writers of `CLOSED_BENIGN` (policy stage, analyst decision), now also enforced by the database | E12, traceability CL-01–10 |
| 4 Local model validation | Done: contracts valid in 30 of 30 cases, 0 of 5 injection cases closed, 9 of 10 routine cases still sent to a person | E13 |
| 5 Reproducibility | Git history, revision and versions recorded | E10 |
| 6 Deployment | Docker and Linux **blocked** on this machine | E14 |
| 7 Final acceptance tests | Run on `2ee3231` from a clean clone | E12 |

Also found and fixed during the audit: alerts differing only past the 300-character title cut were merged; titles of other alerts were passed to the models.

The reviewer was the author of the code. An independent security review is still required.

## End-to-end audit and release preparation · 2026-12-29

| Item | State | Evidence |
|---|---|---|
| Case data compared with the ledger on verify, replay and the case page (F1) | Fixed; appending forged entries is still possible (F10) | E16 |
| Abandoned investigations recovered in about 90 s, not 15 minutes (F2) | Fixed | E16 |
| Approval queue reports the true total (F9) | Fixed | E16 |
| Provisioning can be rerun by a non-superuser owner and no longer prints the password (F11, F12) | Fixed | E17 |
| Full alert-to-replay workflow with the local model and live NVD and CISA KEV | Passed | E17 |
| Container, Linux and hosted deployment | **Not run** | |

[Acceptance report](END_TO_END_ACCEPTANCE_REPORT.md).

## Differences from the proposed repository layout

`frontend/src/features` and `hooks`, `eval/datasets` and `benchmarks`, and `infrastructure/` were not created: there was nothing to put in them that did not fit a plainer place.

## First CI run · 2026-12-30

The source is public at https://github.com/Unknown1502/SentinelLedger. The [`verify` workflow passed](https://github.com/Unknown1502/SentinelLedger/actions/runs/52599211069) on Linux: tests, images, the Compose stack as the restricted role, the end-to-end check and browser tests (E21). The demonstration was deployed later the same day ([record](DEPLOYED_ACCEPTANCE_REPORT.md)).
