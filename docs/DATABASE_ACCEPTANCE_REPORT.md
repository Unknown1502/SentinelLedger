# Database acceptance report

29 December 2026. Application code: revision `f1e8406` (the repository head at the time, `ea54e13`, adds documents only).
No application code was changed during this work.

## Result

SentinelLedger runs on an existing local PostgreSQL 17.7 server under a restricted database role. The migration,
privilege, workflow, restart, recovery and test checks below passed, and no application defect was found.

This is acceptance of a local installation. It is not a production approval; see
[Limitations](#10-limitations-and-open-items).

## 1. Server

| Item | Value |
|---|---|
| Server | PostgreSQL 17.7, 64-bit Windows, already installed |
| Service and port | `postgresql-x64-17`, 5432 |
| Password storage | `scram-sha-256` |
| Client access rules | local connections only (`127.0.0.1`, `::1`, local) |

No server or cluster was added, and the service was not restarted. A second PostgreSQL server on the same machine
was not changed or used.

## 2. Databases and roles

| Database | Owner | Use |
|---|---|---|
| `sentinelledger` | `sentinel_owner` | application data |
| `sentinelledger_test` | `sentinel_test` | automated tests only; its contents are destroyed by them |

| Role | Superuser | Create databases | Create roles | Use |
|---|---|---|---|---|
| `sentinel_owner` | no | no | yes | migrations and provisioning |
| `sentinel_app` | no | no | no | the running API and worker |
| `sentinel_test` | no | yes | yes | test suite; may also set `session_replication_role` to simulate tampering |

The server's administrator ran a one-time script that created `sentinel_owner`, `sentinel_test` and the two
databases ([script](acceptance/evidence/scripts/setup_local_postgres.ps1),
[SQL](acceptance/evidence/scripts/setup_local_postgres.sql)). It stops without changing anything if those names
already belong to something else. `sentinel_app` was then created by the project's own
[`deploy/provision_db.py`](../deploy/provision_db.py), run twice as `sentinel_owner`.

The databases and roles that existed beforehand have the same owners, access lists and attributes afterwards.
The only additions are the five objects above.

## 3. What the runtime role can do

| Tables | Read | Insert | Update | Delete |
|---|---|---|---|---|
| `ledger_entries` | yes | yes | no | no |
| `alembic_version`, `checkpoint_migrations` | yes | no | no | no |
| `ioc_cache`, `api_quota_state`, `provider_request_logs`, `checkpoints`, `checkpoint_blobs`, `checkpoint_writes` | yes | yes | yes | yes |
| all other application tables | yes | yes | yes | no |

It owns nothing, belongs to no other role and has no `TRUNCATE` right. The server refused each of these:
updating, deleting or truncating ledger entries; disabling or dropping triggers; setting
`session_replication_role`; creating a table or a role; changing the migration record; deleting a case.

`sentinel_test` cannot connect to `sentinelledger` (`permission denied for database`), so the destructive test
fixtures cannot reach application data even if pointed at it by mistake. During the runs below the API process was
given only the runtime database address and its API tokens, and the server showed only `sentinel_app` sessions.

## 4. Migrations and schema

- `alembic current` and `alembic heads`: `0003`. `alembic check`: no new upgrade operations.
- All 33 named constraints and 11 indexes in the models exist, including both partial unique indexes.
- The triggers `ledger_entries_no_change`, `ledger_entries_no_truncate` and `cases_closure_needs_record` are enabled.
- The four LangGraph checkpoint tables exist, with 10 checkpoint migration rows.

## 5. Real workflow

Production mode, the local model `qwen2.5:7b-instruct`, live NVD and CISA KEV, one synthetic alert (`BM-12`,
an exploit attempt for CVE-2021-44228). Case `e2697fa4-6918-46fc-8a16-d3d260edcd30`.

| Step | Result |
|---|---|
| Ingest through the API | accepted; alert and case stored |
| Background worker | finished in 167 s, waiting for an analyst |
| Evidence | CISA KEV: known exploited. NVD: CVSS 10.0. VulnCheck: not configured, recorded as such |
| Investigator | `suspicious`, confidence 0.75, passed validation |
| Skeptic | `challenge`, passed validation |
| Policy gate | no automatic closure (PG-01 to PG-04, PG-06 to PG-09 and PG-13 not met) |
| Viewer tries to approve | refused (403) |
| Analyst approves in the browser | `CONTAINMENT_APPROVED`; nothing is executed |
| Second decision | refused (409) |
| Ledger | 7 entries; chain valid; case records match it |
| Replay | same policy decision; no provider or model called |
| Stored rows | approval, analyst label, 2 cache rows, 2 quota rows, 7 checkpoints |

A separate read-only script, which imports nothing from the application, recomputed all three chains (19 entries):
none failed, all 13 evidence references resolve, and every waiting case has a pending approval request.

## 6. Persistence and recovery

| Check | Result |
|---|---|
| Backend killed while the investigator was running (case `ec47b445-a99e-4aa2-86b3-d515dd9fc3a2`) | database showed it in progress: 2 stages done, 3 ledger entries, 4 checkpoints |
| Backend and worker restarted | first case identical; abandoned case taken up again |
| Recovered case | finished on attempt 2, 230 s after the restart (lease wait and model time); 7 checkpoints |
| Repeated work | each of the 5 stages recorded once; earlier ledger entries unchanged |
| All 4 application connections terminated by the server | API stayed ready; first case read back identical; a third alert finished on its first attempt |
| API and dashboard both stopped and started | no application sessions while stopped; all 3 cases identical and verified |

"Identical" covers the API response and the stored case, alert, ledger, stage runs, approval, analyst label,
checkpoint counts, cache and quota rows.

A model call that is in progress when the backend dies is made again after recovery. Only the completed call is
recorded.

## 7. Ledger integrity

The three real cases verify, and the runtime role was refused when it tried to change their ledger rows. Detection
of tampering by an administrator was tested in `sentinelledger_test` by the suite; no real record was altered.

## 8. Tests

| Run | Database | Result |
|---|---|---|
| Full backend suite, `pytest -q -rs` | `sentinelledger_test` | **299 passed, 4 skipped** (the live tests) |
| Live tests, `LIVE_TESTS=1 pytest tests/live` | none | **4 passed** (NVD, CISA KEV, local model) |
| Browser suite, `npx playwright test` (Microsoft Edge) | `sentinelledger_test`, demo mode | **6 passed** |
| Real workflow and recovery checks | `sentinelledger` | **45 of 45 passed** |
| Schema and privilege checks | `sentinelledger` | **19 of 19 passed** |

Suite breakdown: unit 108, integration 96, security 94, end to end 1. By area this includes ledger 10, record
consistency 14, worker lease 2, quota broker 12, restricted role 16 and closure paths 7.

The server's list of databases and roles and the row counts of `sentinelledger` were the same before and after the
suite. The browser suite used a temporary restricted role, `sentinel_app_test`, which was removed afterwards. The
simulated intelligence it needs was kept out of the application database.

## 9. Credentials

- The settings file was first written inside the project folder, which is synchronised by OneDrive. It was
  git-ignored and never committed. It now lives in `%LOCALAPPDATA%\SentinelLedger\local.env`, readable only by the
  owner's Windows account.
- Because a synchronised copy may remain, the passwords of `sentinel_owner` and `sentinel_test` were replaced; the
  old ones are refused. The runtime password and API tokens were generated after the move.
- A search for the current passwords and tokens found none in the run logs, the repository or the setup scripts.

To start the API with these settings (PowerShell, from `backend/`, with the runtime requirements installed):

```powershell
Get-Content "$env:LOCALAPPDATA\SentinelLedger\local.env" |
  Where-Object { $_ -match '^(DATABASE_URL|SENTINEL_API_TOKENS)=' } |
  ForEach-Object { $name, $value = $_ -split '=', 2; Set-Item -Path "Env:$name" -Value $value }
python -m app.serve
```

This loads only what the service needs. Without model settings, every case goes to an analyst.

## 10. Limitations and open items

| Item | Effect |
|---|---|
| The owner's password is in the same local file as the runtime password | whoever can read the file can act as owner, including disabling triggers. Keep owner credentials off any host that runs the service |
| PostgreSQL lets any role connect to a database unless that right is revoked | `sentinel_app` could open the server's other databases. It has been granted nothing in them, and they were not opened or changed |
| `provision_db.py` sends the runtime password inside `CREATE ROLE`/`ALTER ROLE` | if that statement fails, the server log records it. No run here failed |
| `sentinel_test` remains | it can create databases and roles. An administrator can remove it and `sentinelledger_test` when testing is over |
| The dashboard was started with `next start` | Next.js warns that this is not supported for its `standalone` build. Pages, the workflow and the browser suite worked. The container image starts `node server.js`, which was not run here; the README still gives `npm run start` |
| Server listens on all interfaces | the access rules above allow only local clients. This setting was not changed |
| Not tested | a PostgreSQL service restart, backup and restore, load on this server, Docker, Linux, a hosted deployment |

## Evidence

In [`acceptance/evidence/`](acceptance/evidence/); local paths are replaced by placeholders.

| File in `logs/` | Content |
|---|---|
| `db-inspect.log`, `db-schema.log`, `db-server.log` | server, roles, schema, privileges, unchanged objects |
| `db-run.log`, `db-api.log`, `db-web.log` | workflow, recovery and their service logs |
| `db-suite.log`, `db-live.log`, `db-browser.log`, `db-browser-api.log` | test output. The warnings in the demo-mode service log are the simulated provider faults the benchmark injects |
| `db-before-tests.txt` | database, role and row counts taken before the suite |

Screenshots are `shots/db-1-case.png` to `db-3-verified.png`; the drivers are the `db_*` files in `scripts/`.
