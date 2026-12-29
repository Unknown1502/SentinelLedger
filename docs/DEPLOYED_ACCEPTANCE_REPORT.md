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
| Backend status (`/readyz`) | NOT TESTED |
| Worker status (BM-11 leaves the queue) | NOT TESTED |
| Live provider status | planned: none, every source simulated; NOT TESTED |
| Browser tests against the deployment | NOT TESTED |
| Ledger verification | NOT TESTED |
| Start and end time (UTC) | NOT TESTED |

## Checks

Deployment steps: [DEPLOY](../deploy/DEPLOY.md). `smoke` is `deploy/smoke_test.py`, run against the deployed addresses.

| # | Check | How | State |
|---|---|---|---|
| 1 | Open the public dashboard in a private window | browser | NOT TESTED |
| 2 | Sign in with the viewer token | smoke, then browser | NOT TESTED |
| 3 | Inspect the sample cases | browser, after smoke | NOT TESTED |
| 4 | Send a fresh synthetic alert | `submission/send_alert.py` | NOT TESTED |
| 5 | The API accepts it | smoke | NOT TESTED |
| 6 | A worker processes it | smoke: BM-11 leaves the queue | NOT TESTED |
| 7 | It is stored in PostgreSQL | smoke `--verify-only` after an API restart | NOT TESTED |
| 8 | Every stage ran and is listed | case page | NOT TESTED |
| 9 | Evidence shows provider, time and "SIMULATED" | case page, BM-11 | NOT TESTED |
| 10 | Investigator verdict cites evidence that exists | case page | NOT TESTED |
| 11 | Skeptic review is shown | case page | NOT TESTED |
| 12 | Policy gate checks are shown; BM-24 is held | smoke, case page | NOT TESTED |
| 13 | Approve with the analyst token | smoke (BM-07) | NOT TESTED |
| 14 | Containment is a proposal and nothing was executed | case page | NOT TESTED |
| 15 | The decision ledger opens | ledger page | NOT TESTED |
| 16 | Every chain verifies | smoke | NOT TESTED |
| 17 | Replay agrees without calling a model or provider | smoke | NOT TESTED |
| 18 | Tampered history is rejected | see below | NOT TESTED |
| 19 | A viewer cannot decide or send alerts; no token is refused | smoke | NOT TESTED |
| 20 | Evidence of the run is recorded here | this file | NOT TESTED |

**Also before handing out access:** sign out and confirm the pages ask for sign-in again; repeat checks 1 to 3 in a second browser.

**Check 18.** Editing and removing ledger entries is tested by the suite ([test_ledger](../backend/tests/integration/test_ledger.py), [test_record_consistency](../backend/tests/integration/test_record_consistency.py)). To show it on the deployment, do it before the address is shared and only on synthetic data: as the database owner, change one stored ledger entry the way `test_a_broken_chain_is_also_reported_on_the_case` does, confirm the case page reports the broken chain, then run `provision_db.py --wipe-all-data` and the smoke test again.

## Known before deploying

- Workers run inside the API process; there is no separate worker service. Run one instance.
- Live NVD and CISA KEV results were verified locally, not in a deployment. A demo-mode service simulates every source.
- The dashboard cannot submit an alert or search cases.
- Dashboard sign-in lasts 8 hours. API tokens do not expire; change them after judging.
- [KNOWN_LIMITATIONS](KNOWN_LIMITATIONS.md) applies unchanged.
