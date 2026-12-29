# Deployed acceptance report

**Status: NOT TESTED. Nothing has been deployed.** No hosting account is connected, so there is no URL, build or log to record. The project's classification stays **integrated local demo**.

This file is to be filled in from the real deployment. Do not mark a row from local or CI evidence.

## Run record

| Field | Value |
|---|---|
| Source commit (as shown by the platform) | NOT TESTED |
| Dashboard URL | NOT TESTED |
| API URL | NOT TESTED |
| Platforms | planned: Vercel (dashboard), Railway (API with workers, PostgreSQL) |
| Environment | planned: `APP_ENV=demo`, simulated intelligence and model, `BENCHMARK_ENABLED=false` |
| Build ID | NOT TESTED |
| Database migration revision | expected `0003`; NOT TESTED |
| Start and end time (UTC) | NOT TESTED |

## Checks

Deployment steps: [DEPLOY](../deploy/DEPLOY.md). `smoke` is `deploy/smoke_test.py`, run against the deployed addresses.

| # | Check | How | State |
|---|---|---|---|
| 1 | Public URL opens in a private window | browser | NOT TESTED |
| 2 | Viewer can sign in | smoke, then browser | NOT TESTED |
| 3 | Sample cases are present | browser after smoke | NOT TESTED |
| 4 | Evidence shows provider, time and "SIMULATED" | browser, BM-11 | NOT TESTED |
| 5 | A fresh synthetic alert can be sent and investigated | `submission/send_alert.py` | NOT TESTED |
| 6 | The API processes it | smoke | NOT TESTED |
| 7 | A worker picks it up | smoke: BM-11 leaves the queue | NOT TESTED |
| 8 | It is stored in the database | smoke `--verify-only` after restart | NOT TESTED |
| 9 | Stage history is visible | case page | NOT TESTED |
| 10 | Cited evidence exists | case page | NOT TESTED |
| 11 | Policy gate result is shown; BM-24 is held | smoke | NOT TESTED |
| 12 | Analyst approval works | smoke (BM-07) | NOT TESTED |
| 13 | Containment is shown as proposed only | case page | NOT TESTED |
| 14 | Every ledger verifies | smoke | NOT TESTED |
| 15 | Replay agrees without calling anything | smoke | NOT TESTED |
| 16 | Unauthorised requests are refused | smoke: no token, wrong role, cross-site | NOT TESTED |
| 17 | After a restart, work resumes and cases verify | restart the API, smoke `--verify-only` | NOT TESTED |
| 18 | Fresh session, second browser, viewer and analyst | browser | NOT TESTED |

## Known before deploying

- Workers run inside the API process; there is no separate worker service. Run one instance.
- Live NVD and CISA KEV results were verified locally, not in a deployment. A demo-mode service simulates every source.
- [KNOWN_LIMITATIONS](KNOWN_LIMITATIONS.md) applies unchanged.
