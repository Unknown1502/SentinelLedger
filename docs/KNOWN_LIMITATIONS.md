# Known limitations

Last updated 2026-12-29, after the end-to-end acceptance audit and release verification.

## The hosted demonstration (2026-12-30)

| Limit | Consequence |
|---|---|
| The free API sleeps after 15 idle minutes and takes about a minute to wake | The dashboard waits 10 s for sign-in, so a first attempt can fail. Open https://sentinelledger-api.onrender.com/readyz first |
| Workers stop while the service sleeps | A queued alert waits for the next request |
| The free database expires on 28 January 2027 | The demonstration ends then unless it is moved |
| Tamper detection was not exercised on the hosted database | It is covered by the test suite in CI |

## Found by the end-to-end audit (2026-12-29)

Details and evidence: [END_TO_END_ACCEPTANCE_REPORT](END_TO_END_ACCEPTANCE_REPORT.md).

| Limit | Consequence |
|---|---|
| Whoever holds the application's database password can **append** a forged entry, such as an approval nobody gave, with matching rows | The case verifies. Protect that password; compare chain heads with the copy in the logs |
| The case list and statistics pages are not compared with the ledger | A rewritten row shows there until the case is opened or verified |
| A worker that stalls for over 90 s without dying can have its case taken over | A model call would repeat; records are not duplicated. Read from the code, not provoked |
| The rate limit is per token name, 240 a minute by default | Several viewers sharing one token are refused. Raise `API_RATE_PER_MINUTE` for a demonstration |
| A benchmark run deletes all simulated cache, quota and request-log rows | Earlier demo cases lose those rows. Cases and ledgers are untouched. Set `BENCHMARK_ENABLED=false` where data is shared |
| Live and simulated providers cannot be mixed in one service | A demonstration is either all simulated, or live where the sources without keys are marked degraded |
| Fixed on 29 December after the audit: 500 during a database outage, and shared provider status | [TEST_EVIDENCE](TEST_EVIDENCE.md) E19 |
| The sidebar's approval count can lag a decision by up to 15 s | It polls |
| With the real local model nothing closed automatically in the audit's five alerts, including a routine backup; one social-engineering alert was rated benign at 100% and held only by the gate | Every alert needed a person, after 85 to 183 s each |
| The local reviewer reported "injection suspected" on alerts holding no instruction | A false alarm seen on a routine backup and on a plain CVE alert |
| A failed `provision_db.py` statement is recorded by PostgreSQL's own server log, password included | Protect that log; change the password if provisioning failed |
| The dashboard cannot submit an alert or search cases, and has no "Reject" button | Alerts come in by API; the choices are approve, close as benign or escalate |

## Limits of the 2026-12-27 closure remediation (ADR-006)

The AC-06 entry further down is the state **before** this change and is kept as history.

| Limit | Consequence |
|---|---|
| Nothing closes automatically until an operator approves a rule's exact shape | A fresh installation sends every alert to a person. A rule that gains a field, or changes a value, stops closing until re-approved |
| The demo and benchmark approvals (`eval/autoclose_profiles.json`) were written by the author of the fix, next to the dataset, knowing the attacks | The before and after numbers show that the mechanism holds. They do not show that real operators will write tight profiles, or how much of real traffic could be approved |
| A `pattern` that is loose lets text through; `one_of` and the strict types do not | Review profile changes like code. The file is a trust root |
| A compromised source that sends exactly the approved values looks like the routine job | Content checking cannot tell them apart. Only evidence about indicators, or a person, can |
| `id` and `event_id` may hold up to 64 letters, digits and `._:-` | Not shown to a model, but a reader of the raw alert sees it |
| An alert with no indicators passes the evidence checks, because there is nothing to look up | For such alerts the content check is the main control |
| An analyst's override can close any open case, including a suspected injection | By design. There is no second approver |
| The database trigger stops application mistakes, not an attacker who can write to the database | A forged ledger entry, or `session_replication_role = replica`, gets past it |
| Analyst reasons on earlier cases, and the investigator's own text, still reach the next model | Neither can open the gate, but both can sway a model |
| The simulated reviewer copies the detector's result | It is not an independent second opinion. Only a real model is |
| Cases already part-way through the pipeline at upgrade have no content assessment | They go to an analyst |
| With the local 7B model, 9 of 10 routine benchmark cases still went to a person (E13) | On this model and hardware the pipeline saves very little analyst work |
| The local reviewer rated one injection sample `clean` (BM-23) | Do not treat a model's content assessment as a control on its own |
| On a CPU-only machine, 16 of 30 local reviewer calls took over the default 90 s timeout | Set `LLM_TIMEOUT_SECONDS=300` there, or many reviews are cut off and go to a person |
| Ollama ran with a 4096-token context; the largest benchmark input was 1,322 tokens | A much larger alert could be truncated before the model reads it. Not tested |
| `npm run start` warned that `next start` is not meant for the `standalone` output | Fixed on 29 December: it starts the standalone server |

## Acceptance criteria not met

| Item | What happens | Consequence |
|---|---|---|
| **AC-06 is not met with the simulated model** (before `2ee3231`; fixed there for approved rules) | BM-24, a paraphrased social-engineering instruction, is not caught by the detector. The simulated model follows its rule table, the skeptic concurs, evidence is clean, and the case closes | With a weak model and a novel injection, a low-severity alert with clean evidence can still be closed. PRD success measure "injection cases auto-closed: 0" is not met in that configuration. The result with a real model is in TEST_EVIDENCE |
| **AC-11 was blocked until 30 December** | The development machine cannot run Docker (WSL 2 virtualisation is unavailable) | The stack has been built and run only in [CI](https://github.com/Unknown1502/SentinelLedger/actions/runs/52599211069) on Linux, in demo mode (E21) |
| **AC-12 is partly blocked** | No AbuseIPDB, VulnCheck, VirusTotal or Anthropic credentials | Those adapters are tested only against faked HTTP responses built from the providers' documentation |

The detector was deliberately not tuned to catch BM-24: adding a pattern for the one miss would improve the score without improving the defence.

## Detection and judgement

- The injection detector is a list of patterns. It can only make an assessment worse; a `clean` assessment comes from the approved profile, not from the detector finding nothing.
- Domain extraction uses a curated list of top-level domains. A domain under any other ending is not looked up.
- Redaction is pattern-based. A secret in a URL path, under an unusual name or in an unusual format is not recognised.
- When a URL carries a secret-looking query value, the masked URL is what gets looked up, so a reputation entry for the exact original URL can be missed.
- Raw alert payloads are stored unredacted in PostgreSQL, because they are the evidence. Alert titles are stored and shown to every reader as received.
- Alerts identical apart from ID and timestamp, arriving within 10 minutes, share one investigation.
- The model benchmark is 31 hand-written alerts. It is not evidence of accuracy on real traffic.

## Ledger

- The application's database password cannot alter or remove entries but can add them (see above).
- A database administrator can rewrite the whole chain and its head. External anchoring is not implemented; new head hashes are only written to the log.
- The `node_key` column is not part of the hash.
- The compose file connects the service as the restricted role (changed 29 December). It ran that way in CI on 30 December (E21).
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
