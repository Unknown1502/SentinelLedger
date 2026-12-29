# Deployed acceptance report

**19 of 20 checks passed against the hosted demonstration on 30 December 2026. Check 18 was not run there.** This is a demonstration with simulated intelligence and model answers and synthetic alerts, not a production deployment.

## Run record

| Field | Value |
|---|---|
| Source commit | `a1fd2da` (Render reports it for the API; the dashboard was uploaded to Vercel from a clean extract of it) |
| Dashboard URL | https://sentinelledger.vercel.app |
| API URL | https://sentinelledger-api.onrender.com |
| Platforms | Vercel Hobby (dashboard); Render free web service (API with workers) and Render free PostgreSQL 17, Virginia |
| Environment | `APP_ENV=demo`, simulated intelligence and model, `BENCHMARK_ENABLED=false` |
| Render deploy | `dep-dcq21bgu01pc73d07q80` |
| Database migration revision | `0003` |
| Backend status (`/readyz`) | 200, `ready`, before and after a restart |
| Worker status (BM-11 leaves the queue) | closed by policy |
| Live provider status | none, every source simulated |
| Browser tests against the deployment | 5 of 5 (Microsoft Edge). The sixth starts a benchmark, which is switched off here |
| Ledger verification | every stored chain verifies and replays |
| Start and end time (UTC) | 29 December 2026, 21:07 to 21:15 |

The database role the service uses was checked on the hosted server: no superuser, database-creation, role-creation or row-security-bypass rights; no update, delete or truncate on the ledger; no right to create objects. Outside network access to the database was closed again after setup.

`deploy/smoke_test.py` ended with `every check passed` (29 checks), and again with `--verify-only` after the API restart.

## Checks

| # | Check | How | State |
|---|---|---|---|
| 1 | Open the public dashboard in a private window | fresh browser profile, Chrome and Edge | PASS |
| 2 | Sign in with the viewer token | smoke, browser | PASS |
| 3 | Inspect the sample cases | all six opened in both browsers | PASS |
| 4 | Send a fresh synthetic alert | `submission/send_alert.py BM-12` | PASS |
| 5 | The API accepts it | `send_alert.py`, smoke | PASS |
| 6 | A worker processes it | smoke: BM-11 leaves the queue | PASS |
| 7 | It is stored in PostgreSQL | smoke `--verify-only` after an API restart: six cases | PASS |
| 8 | Every stage ran and is listed | ledger entries of every case | PASS |
| 9 | Evidence shows provider, time and "SIMULATED" | case page | PASS |
| 10 | Investigator verdict cites evidence that exists | every case: no cited identifier missing | PASS |
| 11 | Skeptic review is shown | case page | PASS |
| 12 | Policy gate checks are shown; BM-24 is held | smoke, case page | PASS |
| 13 | Approve with the analyst token | smoke (BM-07), browser test | PASS |
| 14 | Containment is a proposal and nothing was executed | case page, browser test | PASS |
| 15 | The decision ledger opens | ledger page of every case | PASS |
| 16 | Every chain verifies | smoke | PASS |
| 17 | Replay agrees without calling a model or provider | smoke | PASS |
| 18 | Tampered history is rejected | see below | **NOT RUN** on the deployment |
| 19 | A viewer cannot decide or send alerts; no token is refused | smoke, browser | PASS |
| 20 | Evidence of the run is recorded here | this file | PASS |

**Also before handing out access:** signing out returned the pages to the sign-in screen, in Chrome and in Edge.

**Check 18.** Editing and removing ledger entries is tested by the suite, which passes in CI ([test_ledger](../backend/tests/integration/test_ledger.py), [test_record_consistency](../backend/tests/integration/test_record_consistency.py)). No stored entry was altered on the hosted database.

## Observed

- The API sleeps after 15 idle minutes and takes about a minute to wake. The dashboard waits 10 seconds for sign-in, so the first sign-in after a sleep can fail: open https://sentinelledger-api.onrender.com/readyz first.
- The browser asks for `/favicon.ico`, which the dashboard does not have (404). Nothing depends on it.
- The browser tests leave one extra sample case, titled `sshd: brute force` with a random suffix.

## Limits

- Workers run inside the API process; there is no separate worker service. One instance.
- Live NVD and CISA KEV results were verified locally, not in this deployment.
- The dashboard cannot submit an alert or search cases.
- Dashboard sign-in lasts 8 hours. API tokens do not expire; change them after judging.
- The free database expires on 28 January 2027.
- [KNOWN_LIMITATIONS](KNOWN_LIMITATIONS.md) applies unchanged.
