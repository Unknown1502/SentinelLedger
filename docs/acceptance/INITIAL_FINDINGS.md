# Initial findings, recorded before any code change

29 December 2026. Baseline `c61a3e0` application code, unmodified. Evidence: the numbered logs and screenshots in this folder. The real-model run was still in progress when this was written and is reported in the acceptance report.

| # | Severity | Finding | Root cause | Evidence |
|---|---|---|---|---|
| F1 | **High** | The application's own database role can rewrite the stored alert, verdict, risk, rationale and evidence, and set a case to `CONTAINMENT_APPROVED` with no approval. The case page shows the forged values while Verify reports the chain intact and Replay succeeds | The case page reads ordinary tables; verification only checks the ledger against itself; the closure trigger guards `CLOSED_BENIGN` only | `12-tamper.log`, `14-side-tables-altered.png` |
| F2 | Medium | After a crash or restart, an in-flight investigation stays "investigating" for 15 minutes | A fixed 15-minute lease that nothing renews or releases | `16-crash*.log` (killed 10:59:39, resumed 11:14:39) |
| F3 | Medium (hosted demo) | Eight dashboards sharing one token: 127 of 473 requests refused with 429 | Rate limit is 240 a minute per token name; one open command centre makes about 39 | `19-ui-load.log` |
| F4 | Medium | The documented Docker quick start connects the application as a PostgreSQL superuser, which can switch the append-only triggers off | `docker-compose.yml` uses `POSTGRES_USER` for the application; the official image makes that user a superuser. Read from configuration, not executed | `docker-compose.yml` |
| F5 | Low | Running the benchmark deletes all simulated cache, quota and request-log rows, including those of earlier demo cases | `_reset_simulated_state` deletes by namespace | `08-db-A.log` (counter and log disagree) |
| F6 | Low | Ingest answers 500, not 503, while the database is down | No handler for database connection errors | `17-outage.log` |
| F7 | Low | Provider page shows a status for `vulncheck_kev` and `vulncheck_nvd` even when they were never called | Health is derived from the quota key they share with `vulncheck_c2` | `20-providers.log` |
| F8 | Cosmetic | Banner reads "threat intelligence come from" when only intelligence is simulated; no favicon (404); README's `npm run start` prints a standalone-build warning | | `17-outage.log`, `05-web-A.log` |

Missing capabilities: no way to submit an alert from the dashboard (API only); no text search of cases; no separate "reject" action (Close as benign and Escalate serve that purpose); no per-user accounts.

By design, worth telling a judge: the original payload, including any secrets in it, is stored as received and shown to analyst and admin tokens; a token keeps working after browser sign-out; a hanging provider delays one investigation by about 50 seconds.
