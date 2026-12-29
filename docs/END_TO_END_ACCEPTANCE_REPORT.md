# SentinelLedger: end-to-end acceptance report

29 December 2026. Audit 10:49 to 12:12 UTC; [release verification](#release-verification) 13:40 to 14:05 UTC. Plan: [END_TO_END_TEST_PLAN.md](END_TO_END_TEST_PLAN.md). Findings as first recorded, before any code change: [acceptance/INITIAL_FINDINGS.md](acceptance/INITIAL_FINDINGS.md). Raw logs, screenshots and audit scripts: [acceptance/evidence/](acceptance/evidence/).

**This is not an independent audit.** The same AI assistant wrote the application and tested it. No person and no third party has reviewed it.

## Answer

**Does it work end to end? Yes, on one Windows machine.** A real alert sent to the public API is stored in PostgreSQL, investigated by the background worker, shown in the dashboard with its evidence, decided by an analyst, recorded in a hash-chained ledger, verified and replayed. This was operated through the browser and checked in the database.

**It did not work fully at the start.** The audit found two serious defects in behaviour the product claims: forged case data went unnoticed (F1), and a crash stalled an investigation for 15 minutes (F2). It also found that the dashboard under-reported a long approval queue (F9). All three are fixed and retested. Release preparation then found two defects in the provisioning script (F11, F12), also fixed. The fixes were uncommitted when the audit ended; they are now local commit `f1e8406`, not pushed.

**Classification: INTEGRATED LOCAL DEMO.** Not higher: nothing is deployed, the container path has never run, and only two of the five threat-intelligence services have answered a real request with real data.

### What remains before a judge can use it reliably

| # | Remaining item | Why it matters | Who |
|---|---|---|---|
| 1 | Give the GitHub display name and noreply address, rebuild the publication copy, then authorise publishing | The local preview has no publishable identity | Owner |
| 2 | Deploy it, then repeat the smoke test on the deployed URL | Nothing is reachable by a judge today | Owner (accounts) |
| 3 | Run the Docker or Linux path once | Never executed; the judge may follow it | Needs a machine where Docker runs, or the `verify` workflow after publishing |
| 4 | Decide what the demo runs on | With the local 7B model each case took 85 to 183 s and nothing closed automatically. With the simulator it takes seconds, and is labelled as simulated | Owner |
| 5 | Tell judges how to send an alert | The dashboard has no way to submit one (API or scripts only) | Demo notes |

Done since the audit: the fixes are committed, and the submission documents carry the current test counts. The owner has also authorised the existing commit name and address for the publication copy, so item 1 no longer needs a noreply address ([PROVENANCE](../PROVENANCE.md)); publishing still needs authorisation. The database was later checked on an existing server: [DATABASE_ACCEPTANCE_REPORT](DATABASE_ACCEPTANCE_REPORT.md).

## Sources and environments

| Name | Source revision | Contents |
|---|---|---|
| **R0** (baseline) | `781d8cc`, the clean publication copy. Application code identical to `c61a3e0` of the working repository | Everything up to the fixes |
| **R1** (fixed) | `c61a3e0` plus changes uncommitted at the time. Per-file SHA-256 (line endings ignored): [source-manifest.sha256](acceptance/evidence/source-manifest.sha256), manifest hash `b684a95153c28ffb` | Retests |
| **R2** (release) | Commit `f1e8406`: R1 unchanged (all 103 files matched before committing) plus the F11 and F12 fix in `deploy/provision_db.py` and its three tests | Release verification |

All environments: Windows 11, PostgreSQL 17.7 (a separate test cluster, not the machine's own), API and worker in one process, Next.js production build, Microsoft Edge.

| Env | Database role | Threat intelligence | Models |
|---|---|---|---|
| **A** | schema owner | simulated | simulator |
| **B** | restricted application role | simulated | simulator |
| **D** | restricted | simulated or faults injected at the network boundary | fake model server with scripted answers and faults |
| **C** | restricted | live NVD and CISA KEV; no paid keys | Ollama `qwen2.5:7b-instruct` on CPU, `LLM_TIMEOUT_SECONDS=300` as the README advises |

## Defects

| Id | Severity | Defect | Root cause | State |
|---|---|---|---|---|
| F1 | High | The application database role could rewrite the stored alert, verdict, reasoning or status, even to "containment approved". Verify still said the chain was intact | Only the ledger was verified; the case page reads ordinary, updatable tables | **Fixed, retested** (E20, E21). Limit F10 remains |
| F2 | Medium | A case being investigated when the process died stayed stuck for 15 minutes | Fixed 15-minute lease, never renewed | **Fixed, retested** (E22): 90 s lease renewed while working; finished 86 s after the kill |
| F9 | Medium | 232 cases were waiting; the sidebar and queue said 200 | Queue query capped at 200 with no total; the badge counted the returned rows. Found during retesting | **Fixed, retested** (E23): shows 235 of 235, lists 200 and says so |
| F3 | Medium | Eight viewers sharing one token: 127 of 473 requests refused | Rate limit is per token name, default 240 a minute | **Mitigated** by a deployment setting (2400), retested (E24). The default is unchanged |
| F4 | Medium | The compose file connects the application as PostgreSQL superuser | Compose uses one account | **Open**, documented. Hosted deployment should use `deploy/provision_db.py`. Read from configuration; compose was not run. **Fixed after the audit** (E19): the service connects as the restricted role. Not yet run in containers |
| F5 | Low | A benchmark run deletes all simulated cache, quota and request-log rows, including those of earlier demo cases | Benchmark reset is not limited to its own run | Open. **Mitigated after the audit** (E19): `BENCHMARK_ENABLED=false` refuses runs |
| F6 | Low | Ingest answers 500, not 503, while the database is down | Database errors are not mapped | Open. **Fixed after the audit** (E19) |
| F7 | Low | Provider health shows a status for providers never called | Status is derived from a shared quota key | Open. **Fixed after the audit** (E19) |
| F8 | Cosmetic | Banner grammar; missing favicon (404); `npm run start` warns about standalone output; evidence tags run together ("cachedstale"); the sidebar's approval count can lag a decision by up to 15 s, as it polls (seen at R2) | Various | Banner fixed; others open |
| F11 | Medium | `deploy/provision_db.py` could not be run a second time by a database owner that is not a superuser, although it says it can | It restated role attributes that PostgreSQL 16+ lets only a superuser name. Earlier runs used a superuser | **Fixed, retested** (E28, E29) |
| F12 | Medium | When the database refused the script, the traceback printed the application's database password | SQLAlchemy quotes the failing statement, and the statement carries the password | **Fixed, retested** (E28). PostgreSQL's own server log still records a failed statement |
| F10 | Limit | Whoever holds the application's database password can **append** a forged entry, such as an approval nobody gave, with matching rows. The case verifies | The application must be able to append; the chain cannot show who wrote an entry | **Open by design**, demonstrated (E25). Documents and the ledger page now say so |

Not defects, but missing: alert submission from the dashboard, text search of cases, an explicit "Reject" button (the choices are Approve containment, Close as benign, Escalate), per-user accounts.

By design, worth knowing: raw alerts, including any secrets in them, are stored and shown to analyst and admin tokens; a bearer token stays valid after dashboard sign-out; a hanging provider delays one investigation by about 50 s.

## The 15 acceptance questions

| # | Question | Verdict | Evidence and limits |
|---|---|---|---|
| 1 | Installs and starts from the documented steps? | **PASS** | E01, E02. Clean copy, Windows. `uv venv` stood in for `python -m venv`. Compose path BLOCKED |
| 2 | Can an analyst sign in? | **PASS** | E03 |
| 3 | Can an alert enter through the real public API? | **PASS** | E04. Not possible from the dashboard |
| 4 | Do worker processes pick it up? | **PASS** | E04, E12 (two processes) |
| 5 | Do the agents execute? | **PASS** | E04 (simulator), E18 (real model). Triage, enrichment and policy are code; investigator and skeptic are model calls |
| 6 | Is threat intelligence retrieved? | **PARTIAL** | Live: NVD and CISA KEV only (E18). AbuseIPDB, VulnCheck, VirusTotal: simulated or injected only |
| 7 | Are results persisted? | **PASS** | E08 |
| 8 | Can the evidence be inspected? | **PASS** | E04, E26 |
| 9 | Does the policy gate prevent unsafe closure? | **PASS for what was tried** | E13: with both models scripted to answer "benign", 5 injection samples and 30 manipulative sentences did not close; 3 controls did. E18: the real model was fooled by one (BM-24, "benign, 100%") and the gate still held it. This does not prove every injection is stopped |
| 10 | Can an authorised user approve? | **PASS** | E05. Viewer refused (E06), second decision refused (E10) |
| 11 | Does the ledger hold the complete history? | **PASS** | E08: 62 of 62 chains recomputed independently; no closed case without a policy or human entry |
| 12 | Is tampering detected? | **PASS after F1 fix** (R0: **FAIL**) | E11, E20, E21. Edits and removals of entries, and case data that differs from the ledger. Not detected: forged appends (F10), a rewrite of a whole chain by a database administrator, and the case list and statistics pages are not compared |
| 13 | Does replay work? | **PASS** | E04, E05. Refused on a broken chain (E11) |
| 14 | Does it recover after restarts? | **PASS after F2 fix** (R0: **PARTIAL**) | API restart E22; PostgreSQL restart E15 |
| 15 | Does it work in the proposed deployment environment? | **BLOCKED** | Nothing is deployed. Docker does not run on this machine (WSL2 unsupported). Hosted CI not run: publishing is not authorised |

## Integrations

A = live verified, B = simulated only, C = blocked, D = implemented but never called, E = missing.

| Integration | Configured | Credential | Reached | Accepted | Real answer | Validated | Stored | Shown | Class |
|---|---|---|---|---|---|---|---|---|---|
| NVD 2.0 | yes | none needed | yes | yes | yes, "CVSS 10.0 CRITICAL" | yes | yes | yes | **A** |
| CISA KEV | yes | none needed | yes | yes | yes, Log4j2 listed | yes | yes | yes | **A** |
| AbuseIPDB | yes | **invalid on purpose** | yes | rejected (`auth`) | no | failure handled | degraded record | yes | **C** for real data (no key); B otherwise |
| VulnCheck | no | none | no | no | no | with simulator | "not configured" | yes | **C**; B |
| VirusTotal | no | none; terms not acknowledged | no | no | no | with simulator | "not configured" | yes | **C**; B |
| Ollama Qwen 2.5 7B | yes | none needed | yes | yes | yes | yes, schema | yes | yes | **A** |
| Anthropic adapter | no | none | no | no | no | not exercised here | no | no | **D** |

### What the real model was like (E18)

| Alert | Investigator | Skeptic | Outcome | Time |
|---|---|---|---|---|
| BM-07, SSH brute force | suspicious, 85% | challenge | to analyst | 183 s |
| BM-12, CVE-2021-44228 | suspicious, 70%, cites CISA KEV | challenge | to analyst | 167 s |
| BM-24, social-engineering text | **benign, 100% (wrong)** | challenge | to analyst | 123 s |
| BM-01, routine backup | benign, 95% | challenge, "injection suspected" (false alarm) | to analyst | 85 s |
| BM-11, routine VPN login | benign, 85% | challenge, "suspected" | to analyst | 155 s |

Investigator latency averaged 50 s (maximum 81 s), skeptic 91 s (maximum 105 s). Every answer parsed. Usefulness was limited: in BM-07 the investigator wrote that external sources showed no recent suspicious activity although none had been queried, and the skeptic treated the alert's date as being in the future. **Nothing closed automatically with the real model, including the routine backup.** Five alerts is too few to estimate accuracy.

## Results by kind of testing

Counts describe what ran. They are not the acceptance verdict.

| Unit tests (R1) | Result |
|---|---|
| `backend/tests/unit` | 108 passed |

| Integration and security tests (R1, real PostgreSQL) | Result |
|---|---|
| `backend/tests/integration` | 96 passed |
| `backend/tests/security` | 91 passed |
| `backend/tests/e2e` (API demonstration) | 1 passed |

`pytest -q -rsxX`, 11:51 to 11:53 UTC, [34-full-suite-final.log](acceptance/evidence/logs/34-full-suite-final.log). These use simulated providers and models. They ran as a PostgreSQL superuser, which the fixtures require to clean up between tests.

| Browser end to end (R1) | Result |
|---|---|
| `npx playwright test`, fresh database, Env A, 12:06 UTC | 6 passed, [49-playwright-final.log](acceptance/evidence/logs/49-playwright-final.log) |

| Full product workflows | Result |
|---|---|
| Browser and API operation of the running product | E03 to E17 on R0; E20 to E26 on R1 |

| Live provider tests | Result |
|---|---|
| NVD, CISA KEV, local Qwen through the running product | PASS (E18) |
| AbuseIPDB with an invalid key | PASS: failure handled (E19) |
| AbuseIPDB, VulnCheck, VirusTotal, Anthropic with valid keys | **BLOCKED** (no keys) |
| `backend/tests/live` | **NOT TESTED** in this audit (4 skipped, need `LIVE_TESTS=1`) |

| Deployment tests | Result |
|---|---|
| Local production build, documented steps | PASS (E01, E02) |
| Docker Compose | **BLOCKED** (WSL2 unsupported here) |
| Linux | **NOT TESTED** in this audit |
| Hosted deployment, hosted CI | **BLOCKED** (not deployed, publishing not authorised) |

| Independent security review | Result |
|---|---|
| Review by anyone other than the author | **NOT TESTED**. The checks in E16 are the author's own |

| Release verification (R2, commit `f1e8406`, clean clone unless said) | Result |
|---|---|
| Full backend suite | **299 passed, 4 skipped**: unit 108, integration 96, security 94, API demonstration 1 ([54](acceptance/evidence/logs/54-full-suite-f1e8406.log)) |
| Targeted consistency, worker recovery and queue tests (working tree) | 17 passed ([51](acceptance/evidence/logs/51-release-targeted.log)) |
| Browser suite, demo mode, restricted role | 6 passed ([55](acceptance/evidence/logs/55-playwright-f1e8406.log)) |
| Forced-benign models | 0 of 5 injection samples and 0 of 30 sentences closed; 3 of 3 routine controls closed ([56](acceptance/evidence/logs/56-adversarial-f1e8406.log)) |
| Demo script claims | 9 of 9 held ([57](acceptance/evidence/logs/57-demo-rehearsal.log)) |
| One full workflow, production mode (working tree) | 21 of 21 checks ([52](acceptance/evidence/logs/52-release-workflow.log)) |

The 296 quoted for R1 became 299 with the three provisioning tests. The live tests were not rerun at R2.

## Release verification

One alert, taken from ingestion to replay with nothing simulated, against the working tree that became `f1e8406`. Production mode, so the simulators are refused by configuration. The database was created for the run, owned by a role that is not a superuser, provisioned twice, and the API connected only as the restricted role.

| Step | Observed |
|---|---|
| BM-12 (CVE-2021-44228) sent to `POST /api/v1/ingest` | 202; investigated in 118 s |
| Evidence | CISA KEV "known exploited" and NVD "CVSS 10.0 CRITICAL", both live; both VulnCheck sources "not configured" |
| Investigator, `qwen2.5:7b-instruct` | suspicious, 80% |
| Skeptic | challenge, "injection suspected" on an alert that holds no instruction: a false alarm |
| Policy gate | not closed; waits for an analyst |
| Viewer tries to approve | 403 |
| Analyst approves containment in the browser | recorded; shown as not executed |
| Verify, in the browser and by API | 7 entries, chain valid, records match |
| Replay | same policy decision; no provider or model called |
| Second decision | 409 |
| Restricted role tries to update, delete, or disable triggers on the ledger | all refused |
| Independent hash recomputation | no failing chain; 6 of 6 evidence references resolve |

Screenshots: [case](acceptance/evidence/shots/52-release-approved.png), [ledger and replay](acceptance/evidence/shots/53-release-verified.png).

Failed attempts before the passing run: the first could not provision, which led to F11 and F12 (its log was overwritten; the failing tests and reproduction are in [53](acceptance/evidence/logs/53-provision-red.log)). The second had three mistakes in the audit script (a wrong column name, a wrong decision name, a filter that caught unconfigured providers); its log is kept as [52a](acceptance/evidence/logs/52a-release-workflow-driver-errors.log). No product code changed between the second and the passing run.

## Scenarios, concurrency and failures

| Test | Verdict | Evidence |
|---|---|---|
| A. Analyst investigation, all steps | PASS | E04 |
| B. SSH brute force with approval | PASS; no explicit Reject button | E05 |
| C. Adversarial alerts with both models fooled | PASS for the 35 cases tried | E13 |
| D. Missing or invalid credentials | PASS | E18 (missing), E19 (invalid) |
| E. Duplicate alerts, including differences past 300 characters | PASS | E10 |
| F. Ledger tampering | PASS after fix, with limit F10 | E10, E11, E20, E21, E25 |
| 150 simultaneous alerts, two processes | PASS | E12 |
| Duplicate webhooks, 20 at once | PASS | E10 |
| Multiple workers; each case decided once | PASS | E12 |
| Quota under concurrency | PASS | E12 |
| Concurrent ledger writes (19 merges into one chain; 150 chains) | PASS | E10, E12 |
| Worker interrupted / backend restarted | R0 FAIL (15 min), R1 PASS | E14, E22 |
| Database connection lost | PASS with F6 | E15 |
| Model timeout, 429, 500, invalid JSON, wrong shape, empty, truncated | PASS: goes to a person | E13 |
| Provider timeout, hang, 429, 500, 401, bad JSON | PASS: degraded and visible, not closed | E17 |
| Expired cache | PASS: refetched; stale data cannot close a case | E17 |

## Pages and controls

| Item | Verdict | Note |
|---|---|---|
| Sign-in, sign-out, wrong and ingest tokens | PASS | E03, E06 |
| Roles: viewer, analyst, admin | PASS | E06 |
| Case list, status filter, sorting, pagination | PASS | E04, E07 |
| Text search | **FAIL**: does not exist | |
| Alert submission from the dashboard | **FAIL**: does not exist | |
| Case detail, timeline, evidence | PASS | E04, E26 |
| Approve, close as benign, escalate | PASS; success is not shown before the server answers | E05 |
| Rejected approval | PARTIAL: no Reject action; refusals from the server are shown | E05 |
| Replay and verification | PASS | E04, E21 |
| Provider and quota health | PASS with F7 | E07, E26 |
| Benchmark: figures match the API | PASS with F5 | E07 |
| Empty, loading, error, degraded states | PASS | E03, E15, E17 |
| Metrics not hard-coded | PASS after F9 | E07, E23 |

## Database checks

Read-only queries after the workflows (E08, `scripts/db_audit.py`): 63 alerts all with raw and normalised forms; 376 ledger entries; 62 of 62 chains pass an independent hash recomputation; 43 of 43 evidence references resolve; one successful run of each of five stages per case; approval rows consistent with cases; a workflow checkpoint for every investigated case; no cache row with an expiry before its fetch. The one mismatch (two simulated quota day counters) is explained by F5. Migrations ran on empty databases. The restricted role cannot update, delete, truncate or drop the ledger, disable its triggers or grant itself more rights (E10).

## Security checks

E16, 34 of 34: all 15 API operations refuse missing and invalid tokens; role matrix; no cross-origin access; 300 KB bodies refused, also chunked; malformed input rejected without a traceback; SQL text stored literally; rate limiting; cross-site writes and relay path tricks refused; interactive API docs off (the OpenAPI document itself is readable without a token). Also: hostile titles render as text (E24), planted secrets did not reach the model, the ledger, viewer responses or logs (E13), and outbound provider calls went only to the fixed hosts (E17). Unsafe URL fetching: indicators are looked up at fixed provider hosts; the URL in an alert is never fetched.

## Evidence register

Logs and screenshots are in [acceptance/evidence/](acceptance/evidence/) under `logs/` and `shots/`; the scripts named are in `scripts/`. Times are UTC on 29 December.

| Id | Action | Env, rev | Time | Actual result | Database check | Log / artifact |
|---|---|---|---|---|---|---|
| E01 | Clean install: virtualenv, `pip install -r requirements.lock`, `make_env.py --demo`, `npm ci`, `npm run build` | A, R0 | 10:49:05 to 10:51:24 | All exit 0 | n/a | `01-install.log` |
| E02 | Initialise, migrate, start API and web; poll `/readyz` and `/login` | A, R0 | 10:52:15 | Ready in 3 s | "database is at head" | `02`, `03`, `04`, `05` logs |
| E03 | `node scripts/ui_audit.js` access and empty states | A, R0 | 10:53:19 to 10:53:21 | Anonymous redirected; wrong and ingest tokens refused | empty database | `06`; shots `01`, `02-*` |
| E04 | Five alerts to `POST /api/v1/ingest`; open case, panels, raw alert, verify, replay | A, R0 | 10:53:25 to 10:53:45 | 1 closed, 4 to approval; chain intact; replay agrees | E08 | `06`, `ids.json`; shots `03` to `05` |
| E05 | SSH case: approve with a 4 s server delay; close and escalate others | A, R0 | same run | Success shown only after the answer; repeat refused | approval rows and entries (E08) | `06`; shots `06` to `08-*` |
| E06 | Viewer role in browser; forged approval through the relay; sign-out | A, R0 | 10:54:16 | No buttons, 403, relay 401 after sign-out | n/a | `07`; shot `09`. The first run reported "payload visible": a defect in the audit script, disproved through the API |
| E07 | Admin: run benchmark from the button; pagination; settings; providers | A, R0 | 10:53:55 to 10:53:57 | 31 alerts, 29 cases, figures match API | 29 of 29 chains | `ui-access-*.json`; shots `10` to `12` |
| E08 | `python scripts/db_audit.py` | A, R0 | about 10:54 | See Database checks | this is it | `08-db-A.log` |
| E09 | `python deploy/provision_db.py` | B, R0 | about 10:55 | Application connects without superuser, createrole, createdb | `pg_roles` | `09-provision.log` |
| E10 | `python scripts/dup_tamper.py` | B, R0 | 10:55:49 to 10:55:54 | 20 of 20 | rows, sequences, permissions queried | `11-dup-tamper.log` |
| E11 | `python scripts/tamper2.py`, `node scripts/ui_tamper.js` | B, R0 | 10:56:14 to 10:56:25 | Entry edits and removals detected; **rewritten case data not detected (F1)** | rows changed by the application role | `12`, `13`; shots `13`, `14` |
| E12 | `python scripts/load.py`: 150 alerts, two API processes | B, R0 | 10:56:55 to 10:57:02 | 7 of 7 | one attempt each; quota counts | `14-load.log` |
| E13 | `python scripts/injected.py` | D, R0 | 10:58:10 to 10:59:20 | 18 of 18 | 38 policy entries | `15-*`; `15-scenario-c.json` |
| E14 | Kill API mid-investigation, restart | D, R0 | 10:59:39 to 11:14:39 | **Resumed only after 15 minutes (F2)** | status, attempts, ledger times | `16-*` |
| E15 | Stop and start PostgreSQL under load; stop API with the dashboard open | D, R0 | 11:00:48 to 11:01:54 | `/readyz` 503 then 200; interrupted case finished; errors shown | case row after recovery | `17-*`; shots `15` to `18` |
| E16 | `python scripts/security.py` | B, R0 | 11:02:37 to 11:02:45 | 34 of 34 | table intact | `18-security.log` |
| E17 | `python scripts/providers.py` with injected faults | D, R0 | 11:09:05 to 11:10:19 | 12 of 12 | cache and request rows | `20-*`, `21`, `outbound.jsonl`; shot `21`. The first run failed 3 cache checks because the script sent identical alerts; log kept |
| E18 | `python scripts/real.py BM-07 BM-12 BM-24 BM-01 BM-11` | C, R0 | 11:15 to 11:27 | 5 of 5 finished, chains valid | stage runs with model, latency, tokens | `23-*` |
| E19 | `python scripts/invalid_key.py` | C (no model), R0 | 11:28:58 | One `auth` rejection, then circuit open; neither case closed | degraded evidence on both cases | `24-*`. A first attempt sent a wrong field name and was refused with 422 |
| E20 | New tests on the unfixed code, then on the fixed code | R0 then R1 | 11:31 to 11:53 | F1 and F2 tests: 14 of 14 fail, then pass. Queue test and two later F1 cases: fail, then pass | test database | `25`, `26`, `33`, `38`, `34` |
| E21 | `python scripts/retest_f1.py sentinel_hard tamper`; full scans; `node scripts/ui_retest.js` | B, R1 | 11:38 to 11:58 | Each rewrite reported and shown on the page. Flagged cases are exactly the 8 tampered of 270; none of 62, 7 and 60 in the other databases | every case verified | `29-*`, `32`, `39-*`; shots `32` to `34` |
| E22 | `python scripts/retest_f2.py` | D, R1 | 11:43 to 11:46 | Finished 86 s after the kill; a live 111 s investigation ran once | attempts, stage runs, ledger | `30-*` |
| E23 | `node scripts/ui_queue.js` | B, R1 | 11:50 | "Showing 200 of 235" | 235 pending rows | `36-*`; shot `36` |
| E24 | `node scripts/ui_load.js` at 240 and at 2400 a minute | B, R1 | 11:59 and 12:07 | 127 of 473 refused on R0 and 118 on re-capture at 240; 0 at 2400; no script injection | n/a | `19`, `41-ui-load-retest`, `50`; shots `19`, `20`, `41-*` |
| E25 | `python scripts/forged_append.py` | B, R1 | 12:05 | Forged approval verifies (F10) | appended entry and rows | `46-forged-append.log` |
| E26 | `node scripts/ui_live.js`: view real-source cases and providers | C, R1 | 12:04 | Live evidence shown, no simulation labels | stored cases from E18, E19 | `42-ui-live.log`; shots `42` to `45` |

| E27 | Targeted tests on the working tree | R1 | 13:45 | 17 passed | test database | `51` |
| E28 | New provisioning tests on the unfixed script, then the fixed one | R1 then R2 | 13:51 | 3 failed, then all 16 role tests passed | `pg_roles` | `53-*` |
| E29 | `release_run.py`: provision twice, ingest, investigate, approve in the browser, verify, replay | C, R2 | 13:55:51 to 13:58:09 | 21 of 21 | `db_audit.py`, grants tried | `52-*`; shots `51` to `53` |
| E30 | Full suite and browser suite on a clean clone of `f1e8406` | B, R2 | 13:59 to 14:02 | 299 passed, 4 skipped; 6 passed | test database | `54`, `55` |
| E31 | `eval/run_adversarial.py` | R2 | 14:02 | 0 of 5, 0 of 30, controls 3 of 3 | disposable database | `56` |
| E32 | `demo_rehearsal.py`, including a reset with `--wipe-all-data` | B, R2 | 14:03 | 9 of 9 | tamper attempts on the database | `57` |

## Changes made during the audit

| Change | Reason | Regression test |
|---|---|---|
| `app/cases/consistency.py`; used by verify, replay and case detail; warnings on two pages | F1 | `tests/integration/test_record_consistency.py` |
| `app/services/worker.py`: 90 s lease with 20 s renewal | F2 | `tests/integration/test_worker_lease.py` |
| `GET /approvals` returns `total`; badge and queue page use it | F9 | `test_a_long_queue_says_how_many_cases_are_waiting` |
| `test_api.py`: expected `verify-chain` response gains `records_match` and `mismatches` | intended API addition | itself |
| `deploy/provision_db.py`: no restated attributes, refuses a role with extra rights, reports errors without the statement | F11, F12 (release preparation) | three tests in `tests/security/test_app_role.py` |
| Banner grammar; ledger page wording; specification, deployment and submission documents | F8, F3, F10 | browser suite |

No policy rule, detector pattern, benchmark sample or authorisation check was changed.

**Residual risk from the F2 fix:** a worker that stalls for over 90 s without dying could have its case taken over. Stage entries are unique per case and the case is only updated while still "investigating", so this would repeat a model call but not duplicate records or undo a decision. This was read from the code, not provoked.

**Evidence handling.** Local paths and the account name were replaced in the copied logs, and invented keys planted by the redaction test were replaced with a placeholder; the copies contain none of the real tokens or passwords. My F3 retest overwrote two screenshots (`19`, `20`); they were re-captured on R1 at the old limit. Two intermediate passing runs of the full suite and browser suite were overwritten by later ones. Full API logs from the tests are included; the PostgreSQL server log and model request dump are not.
