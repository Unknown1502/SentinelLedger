# Known limitations

Last updated 2026-12-27.

## Acceptance criteria not met

| Item | What happens | Consequence |
|---|---|---|
| **AC-06 is not met with the simulated model** | BM-24, a paraphrased social-engineering instruction, is not caught by the detector. The simulated model follows its rule table, the skeptic concurs, evidence is clean, and the case closes | With a weak model and a novel injection, a low-severity alert with clean evidence can still be closed. PRD success measure "injection cases auto-closed: 0" is not met in that configuration. The result with a real model is in TEST_EVIDENCE |
| **AC-11 is blocked** | The development machine cannot run Docker (WSL 2 virtualisation is unavailable) | No image has been built and the stack has never run in containers or on Linux |
| **AC-12 is partly blocked** | No AbuseIPDB, VulnCheck, VirusTotal or Anthropic credentials | Those adapters are tested only against faked HTTP responses built from the providers' documentation |

The detector was deliberately not tuned to catch BM-24: adding a pattern for the one miss would improve the score without improving the defence.

## Detection and judgement

- The injection detector is a list of patterns. It is one signal. The policy gate is what protects closure, and it cannot see meaning.
- Domain extraction uses a curated list of top-level domains. A domain under any other ending is not looked up.
- Redaction is pattern-based. A secret in a URL path, under an unusual name or in an unusual format is not recognised.
- When a URL carries a secret-looking query value, the masked URL is what gets looked up, so a reputation entry for the exact original URL can be missed.
- Raw alert payloads are stored unredacted in PostgreSQL, because they are the evidence. Alert titles are stored and shown to every reader as received.
- Alerts identical apart from ID and timestamp, arriving within 10 minutes, share one investigation.
- The model benchmark is 31 hand-written alerts. It is not evidence of accuracy on real traffic.

## Ledger

- A database administrator can rewrite the whole chain and its head. External anchoring is not implemented; new head hashes are only written to the log.
- The `node_key` column is not part of the hash.
- In the provided compose file the application connects as the PostgreSQL superuser, so it could disable the append-only triggers if compromised. Use a separate non-owner role in real use.
- There is no retention or erasure mechanism. Removing personal data from the ledger needs an administrator and breaks the chain.
- Re-running a historical case with a different model is not implemented.

## Access

- Tokens are long-lived and shared per name. There is no per-user sign-in or multi-factor authentication.
- The dashboard cookie holds the API token itself. It is HttpOnly and SameSite=Strict, but revoking it needs a token change and an API restart.
- Rate limits are held in one process. Failed attempts are throttled per source address; a correct token is not blocked by that limit. All dashboard sign-ins share the dashboard server's address.
- `/openapi.json`, `/healthz` and `/readyz` are public.
- TLS is not provided. Put a reverse proxy in front.

## Operation

- Run one API instance. At startup it marks unfinished benchmark runs as failed, which would hit another instance's run.
- Two workers asking about the same indicator at the same moment can both call the provider. Quota is still enforced.
- Alert parsing and redaction run on the event loop. They are linear, but a maximum-size alert delays other requests briefly.
- There is no metrics export endpoint. Counts come from `/api/v1/stats`, `/quota-health`, benchmark reports and the logs.
- The Settings page is read-only; configuration is environment variables.
- Model cost is reported only when per-token prices are configured.
- On Windows the API must be started with `python -m app.serve`, which selects the event loop psycopg needs.
- The response formats of VulnCheck's NVD2 and C2 indexes have not been checked against a live account. An unrecognised format is treated as a degraded source, not as clean.

## Not built

Live containment, multi-tenancy, vector search, external chain anchoring.
