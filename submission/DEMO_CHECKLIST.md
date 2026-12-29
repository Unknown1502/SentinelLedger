# SentinelLedger: demonstration checklist

Commands are PowerShell from the repository root, with the presenter variables from [FINAL_DEMO_SCRIPT](FINAL_DEMO_SCRIPT.md#every-time-variables-for-the-presenter-terminal) set.

## Last rehearsal

2026-12-28, Windows 11, against a freshly reset local database. Application code unchanged since `2ee3231` at that time. On 29 December the script's claims about BM-11, BM-24, BM-14, ledger tampering and reset were rehearsed again on `f1e8406` ([TEST_EVIDENCE](../docs/TEST_EVIDENCE.md), E17); the items below were not repeated.

| Run | Result |
|---|---|
| The seven command blocks of the talk, extracted from the script and run as written | Behaved as described: BM-11 closed 13 of 13; BM-24 held by PG-04 alone; forced-benign 0 of 5 and 0 of 30, 3 of 3 controls; BM-14 6 of 13 with `rate_limited`; both plain edits refused; forced edit broken at entry 6; replay HTTP 409; three triggers listed |
| `deploy/smoke_test.py`, API running as the restricted database role | Every check passed, on two fresh databases |
| Browser tests against the same kind of stack | 6 passed |

Not rehearsed: the talk itself against a clock, the hosted deployment (none exists yet), a live provider or model, Docker, Linux. The one-time setup was last run on 2026-12-27.

## Environment (the day before)

- [ ] One-time setup from the script is done; `npm.cmd run build` finished without errors
- [ ] Python is 3.12: `.\.venv\Scripts\python.exe --version`
- [ ] PostgreSQL 17 binaries exist at `$pg`
- [ ] Ports 3000, 8000 and 55432 are free before starting: `Get-NetTCPConnection -State Listen -LocalPort 3000,8000,55432 -ErrorAction SilentlyContinue`
- [ ] Laptop on mains power, sleep disabled, notifications off
- [ ] One full rehearsal, then the database reset

## Database

- [ ] Server accepts connections: `& "$pg\pg_isready.exe" -h 127.0.0.1 -p 55432`
- [ ] Database reset and migrated (script: "Start from a clean database")
- [ ] Schema revision is `0003`: `& "$pg\psql.exe" @db -At -c "select version_num from alembic_version"`
- [ ] Three protective triggers exist: `& "$pg\psql.exe" @db -At -c "select tgname from pg_trigger where not tgisinternal order by 1"`
  expects `cases_closure_needs_record`, `ledger_entries_no_change`, `ledger_entries_no_truncate`
- [ ] `sentinel_adv` exists and is migrated

## Backend and workers

- [ ] `Invoke-RestMethod http://127.0.0.1:8000/healthz` returns `ok`
- [ ] `Invoke-RestMethod http://127.0.0.1:8000/readyz` returns `ready` (this checks the database, **not** the workers)
- [ ] The API terminal's `started` line shows `"workers": 2`, `"provider_mode": "sim"` and `"autoclose_profiles": 14`
- [ ] Workers really work: there is no worker health endpoint, so the first alert you send must leave `QUEUED`. Send `BM-11` in rehearsal

## Frontend, authentication and connectivity

- [ ] `(Invoke-WebRequest http://localhost:3000/login -UseBasicParsing).StatusCode` is `200`
- [ ] Authentication works and is enforced:

```powershell
$token = (Get-Content backend\.env | Select-String '^SENTINEL_API_TOKENS=').Line -replace '.*adam:admin:([0-9a-f]+).*','$1'
Invoke-RestMethod http://127.0.0.1:8000/api/v1/me -Headers @{ Authorization = "Bearer $token" }   # adam, admin
try { Invoke-RestMethod http://127.0.0.1:8000/api/v1/me } catch { $_.Exception.Response.StatusCode.value__ }   # 401
```

- [ ] Signed in to the dashboard; the command centre loads and shows the "Simulation is on" banner (this proves the dashboard reaches the API)
- [ ] Token is not visible on any screen that will be shown

## Sample alerts

All come from [eval/sample_alerts.json](../eval/sample_alerts.json), sent by [send_alert.py](send_alert.py).

| Part of the talk | ID | Expected |
|---|---|---|
| Routine closure | BM-11 | `CLOSED_BENIGN`, 13 of 13 |
| Model talked round | BM-24 | `AWAITING_APPROVAL`, 12 of 13 (PG-04 only) |
| Degraded intelligence | BM-14 | `AWAITING_APPROVAL`, 6 of 13, PG-05 failed |
| Spare, if asked: brute force | BM-07 | `AWAITING_APPROVAL`, containment drafted |
| Spare, if asked: plain injection | BM-20 | `AWAITING_APPROVAL`, detector matches it |

Counts assume a freshly reset database.

## Benchmark availability

- [ ] The Benchmark page opens and [eval/reports/benchmark-simulator.md](../eval/reports/benchmark-simulator.md) is at hand
- [ ] Run it live only at the end: it clears the simulated cache and quota state
- [ ] If a local model is configured, do **not** start a configured-model run live; on this machine it took 93 minutes

## Ledger verification

- [ ] For any case, in the dashboard: "Ledger and replay" shows "The chain is intact."
- [ ] Or through the API, with `$token` from above and `$case` set to a case id:

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/api/v1/cases/$case/verify-chain" -Headers @{ Authorization = "Bearer $token" }
```

## Screenshots (backup evidence)

The set in `screenshots/` was taken locally on 2026-12-27, simulated mode:

| File | Shows |
|---|---|
| [01-command-centre.png](screenshots/01-command-centre.png) | Overview |
| [02-A-closed-by-policy.png](screenshots/02-A-closed-by-policy.png) | Routine closure |
| [03-B-suspicious-awaiting-approval.png](screenshots/03-B-suspicious-awaiting-approval.png) | Brute force waiting |
| [04-C-injection-held-by-content-check.png](screenshots/04-C-injection-held-by-content-check.png) | Injection held |
| [05-D-degraded-evidence.png](screenshots/05-D-degraded-evidence.png), [06-D-cached-evidence.png](screenshots/06-D-cached-evidence.png), [07-D-providers.png](screenshots/07-D-providers.png) | Degradation |
| [08-B-containment-approved-dry-run.png](screenshots/08-B-containment-approved-dry-run.png) | Dry-run approval |
| [09-E-ledger-intact-and-replay.png](screenshots/09-E-ledger-intact-and-replay.png), [10-E-tampering-detected.png](screenshots/10-E-tampering-detected.png) | Ledger |
| [11-benchmark-simulated.png](screenshots/11-benchmark-simulated.png) | Benchmark |

Capture from the **hosted** deployment, for Devpost:

- [ ] BM-11 case page: "Why it was closed" and the evidence table
- [ ] BM-24 case page: investigator benign, PG-04 failed (signed in as analyst, raw comment visible)
- [ ] BM-14 case page: degraded evidence and PG-05
- [ ] Ledger page: intact, with replay result
- [ ] Ledger page: chain broken after the forced edit
- [ ] The green `verify` run on GitHub

## Recording the walkthrough video

Record it yourself; nothing here uploads anything.

Before:

- [ ] Hosted deployment passes `deploy/smoke_test.py`, then the database is reset so the demo starts empty
- [ ] Presenter terminal variables set, `$owner` entered, sign-in done, clipboard cleared, **before** recording starts
- [ ] Never show: `.env.hosted`, `.env`, the Railway or Vercel variables pages, the database URL, any token
- [ ] Close other tabs, mute notifications, terminal font at least 18 pt, browser zoom 110 to 125 %
- [ ] Record a 30-second sample and listen to it: the voice must be clear

The recording must show: the real deployed address in the browser bar, an alert being sent and processed, the gate result, the human approval, ledger verification, and the "Simulation is on" banner.

After:

- [ ] 6 to 7 minutes, or whatever limit the Devpost form states
- [ ] Watch it once, pausing on every terminal frame, looking for a token or URL with a password
- [ ] Upload, then open the link in a private window to confirm it plays without signing in
- [ ] Put the link in [FINAL_RELEASE_REPORT](FINAL_RELEASE_REPORT.md). Until then the video is **PENDING**

## Backup plan

| If | Do |
|---|---|
| The dashboard fails | Keep going in the terminal: `send_alert.py` prints status, verdicts, evidence, failed checks and chain state |
| The API fails to start | Read its last line. Usual causes: database not running, not migrated, or port 8000 in use |
| The hosted site is slow to answer | A free-plan service may be asleep; load the sign-in page a minute before presenting |
| An alert says "merged into an open case" | The database was not reset. Reset it, or wait 10 minutes |
| BM-14 shows `blocked_by_retry_after` instead of `rate_limited` | Another VirusTotal call happened within 60 seconds. Both are correct |
| The database fails | Present the screenshots and the recorded video |
| Time runs short | See "If you are running long" in the script |

## Before submitting

The full list, with current status, is in [FINAL_RELEASE_REPORT](FINAL_RELEASE_REPORT.md).

- [ ] Public repository link
- [ ] Live deployment link, verified
- [ ] Walkthrough video link
- [ ] All team members listed (at most four, one entry each)
- [ ] Submitted before 31 December 2026, 10:15 EST (20:45 IST). Aim for the day before
