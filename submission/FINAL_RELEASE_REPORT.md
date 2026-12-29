# Final release report

As of 30 December 2026. **Not ready to submit:** the source is public, CI passes and the demonstration is deployed, but there is no video.

Deadline: **31 December 2026, 10:15 EST (20:45 IST)**, confirmed on the [event page](https://zyrelyx-global-ai-hackathon.devpost.com/). Judging 1 to 8 January 2027.

States: **PASS** (run and passed), **FAIL** (run and failed), **BLOCKED** (needs an account, credential or machine), **PENDING OWNER** (needs the owner's decision or action), **NOT TESTED**.

## Dashboard

| # | Deliverable | State | Evidence or what is missing |
|---|---|---|---|
| 1 | Eligibility confirmed | CONFIRMED BY OWNER | A student of legal age, entering alone (30 December) |
| 2 | Licence selected | PASS | Apache-2.0, chosen by the owner on 30 December: [LICENSE](../LICENSE) |
| 3 | GitHub authentication | PASS | `gh` signed in as the repository owner, with `repo` and `workflow` access (30 December) |
| 4 | Public repository published | PASS | https://github.com/Unknown1502/SentinelLedger, `main`; remote history read back after the push: 16 commits, one author, no co-author line |
| 5 | GitHub CI passed | PASS | [Run 52599211069](https://github.com/Unknown1502/SentinelLedger/actions/runs/52599211069) on `730c62e`, first attempt (E21) |
| 6 | Linux build passed | PASS | 310 tests passed, 4 skipped; dashboard built (E21) |
| 7 | Docker build and Compose smoke test passed | PASS | API, migration and dashboard images; smoke test and 6 browser tests (E21). There is no worker image |
| 8 | Cloud database deployed | PASS | Render free PostgreSQL 17, restricted service role |
| 9 | Backend deployed | PASS | Render free web service, https://sentinelledger-api.onrender.com |
| 10 | Worker deployed | PASS | Workers run inside the API process; BM-11 was investigated and closed |
| 11 | Frontend deployed | PASS | Vercel, https://sentinelledger.vercel.app |
| 12 | Live end-to-end workflow passed | PASS | 19 of 20 checks; tamper detection not run on the deployment ([report](../docs/DEPLOYED_ACCEPTANCE_REPORT.md)) |
| 13 | Public judge access verified | PASS | A viewer can sign in and read; cannot send, decide or benchmark. First sign-in after a sleep can fail |
| 14 | Final ZIP validated | NOT TESTED | This file is inside the archive, so the result for the built archive is recorded in the verification file beside it |
| 15 | Video recorded and uploaded | PENDING OWNER | [VIDEO_RECORDING_GUIDE](VIDEO_RECORDING_GUIDE.md) |
| 16 | Devpost submission completed | PENDING OWNER | Text drafted in [SUBMISSION_DESCRIPTION](SUBMISSION_DESCRIPTION.md). Nothing entered |

Live model: the local `qwen2.5:7b-instruct` passed on this machine (E13, E17); the hosted demonstration uses the labelled simulator. Live intelligence: NVD and CISA KEV verified locally on `f1e8406` (E17, E18), adapters unchanged since; AbuseIPDB, VulnCheck, VirusTotal and Claude are BLOCKED for lack of credentials.

## Source

| Commit | What it is |
|---|---|
| `f1e8406` | Code that passed the local model, live source and database acceptance runs (E17, E18) |
| `7ddee48`, `681b651`, `615317f` | Fixes after the audit (E19). `615317f` is the current code |

After `615317f`, no application code has changed: later commits change documents, the Compose image naming, the CI runner and their tests. Published commits have different identifiers; the table is in [PROVENANCE](../PROVENANCE.md).

## Verification (29 December, Windows)

| Check | Result |
|---|---|
| Backend tests on `615317f`, on a scratch PostgreSQL 17 and on the existing 17.7 server's test database | 308 passed, 4 live tests skipped, on both |
| Backend tests with the two release checks added, scratch PostgreSQL 17 (E20) | 310 passed, 4 live tests skipped |
| CI stack job rehearsed without Docker, including restart and re-verification (on `615317f`) | 7 of 7 steps, 6 of 6 browser tests |
| Compose file after the image naming change | accepted by `docker compose config`; images never built |
| Application routes reachable without a token | `/healthz` and `/readyz` only, of 17; `/openapi.json` is also public |

Details: [TEST_EVIDENCE](../docs/TEST_EVIDENCE.md) E19 and E20.

## URLs

| What | URL |
|---|---|
| Public repository | https://github.com/Unknown1502/SentinelLedger |
| CI run | https://github.com/Unknown1502/SentinelLedger/actions/runs/52599211069 (passed) |
| Dashboard | https://sentinelledger.vercel.app |
| API health | https://sentinelledger-api.onrender.com/readyz |
| Video | PENDING |

## Event requirements

| Requirement on the event page | State |
|---|---|
| Working build in a live or inspectable environment | Deployed: https://sentinelledger.vercel.app |
| Source code or architecture documentation | Published |
| Technical walkthrough video | PENDING OWNER |
| Architecture and setup summary | Ready: [ARCHITECTURE_PRESENTATION](ARCHITECTURE_PRESENTATION.md), [README](../README.md) |
| Third-party disclosure (rules page) | Ready: [THIRD_PARTY_NOTICES](../THIRD_PARTY_NOTICES.md), [PROVENANCE](../PROVENANCE.md) |

The public pages do not mention a ZIP upload; check the submission form. The page lists "Real-World Utility & Scalability (25%)" twice, which would total 125%; ask the organiser if it matters.

## Judging criteria: strengths and gaps

| Criterion | Weight | Shown by | Gap a judge may see |
|---|---|---|---|
| Technical architecture | 35% | LangGraph with PostgreSQL checkpoints, quota broker, policy gate, restricted role, hash-chained ledger, recovery tests | Two model stages only; one API instance |
| Innovation | 25% | Closure needs proof that an alert is routine, not detection of attacks; forced-benign test | Shown on a small, self-written set |
| Real-world utility | 25% | Analyst queue with evidence, reasons and approvals | No SIEM connector, no per-user sign-in, alerts cannot be submitted from the dashboard |
| Execution and demo | 15% | Documentation, browser tests, recording guide | **No video yet.** The free API sleeps when idle, so a first visit is slow |

## Remaining limitations

- Not production ready; production approval was denied; no independent security review.
- The application's database password can be used to add forged ledger entries.
- The screenshots in `submission/screenshots/` were taken before the 29 December fixes.
- The hosted demonstration uses simulated intelligence and model answers, on free plans that sleep and expire.
- Full list: [LIMITATIONS_AND_DISCLOSURES](LIMITATIONS_AND_DISCLOSURES.md) and [KNOWN_LIMITATIONS](../docs/KNOWN_LIMITATIONS.md).

## Deviations from the release plan

- No separate worker service: the code has no standalone worker program, and adding one was not needed to deploy.
- Deployed on Render rather than Railway, to avoid a paid subscription. Configuration is set on the platform, not in a config file.
- No CORS setting: the browser never calls the API directly.

## Checklist

Owner actions are in [FINAL_OWNER_CHECKLIST](FINAL_OWNER_CHECKLIST.md).

Release checks:

- [x] Dependency audits: no known vulnerabilities (28 December; dependencies unchanged since)
- [x] Third-party components and licences disclosed
- [x] Publication copy rebuilt, then secret scan and attribution audit, immediately before the first push
- [x] `verify` workflow green on GitHub
- [x] Hosted deployment passes `smoke_test.py`
- [ ] All links checked from a private browser window
- [ ] Video link plays without signing in
- [ ] Submitted
