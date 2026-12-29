# Final release report

As of 29 December 2026. **Not ready to submit:** the source is not published, nothing is deployed and there is no video.

Deadline: **31 December 2026, 10:15 EST (20:45 IST)**, confirmed on the [event page](https://zyrelyx-global-ai-hackathon.devpost.com/). Judging 1 to 8 January 2027.

States: **PASS** (run and passed), **FAIL** (run and failed), **BLOCKED** (needs an account, credential or machine), **PENDING OWNER** (needs the owner's decision or action), **NOT TESTED**.

## Dashboard

| # | Deliverable | State | Evidence or what is missing |
|---|---|---|---|
| 1 | Eligibility confirmed | PENDING OWNER | Students only, of legal age, at most four, one entry each |
| 2 | Licence selected | PENDING OWNER | None in the repository. Apache-2.0 is suggested for its explicit patent grant |
| 3 | GitHub authentication | PENDING OWNER | `gh` is not signed in (checked 29 December) |
| 4 | Public repository published | PENDING OWNER | Needs explicit approval. Target `https://github.com/Unknown1502/SentinelLedger`, no branches yet (checked 29 December) |
| 5 | GitHub CI passed | NOT TESTED | Runs on the first push |
| 6 | Linux build passed | NOT TESTED | Same. Checked beforehand: both Python locks resolve for Linux, frontend import names match, the workflow lints clean |
| 7 | Docker build and Compose smoke test passed | NOT TESTED | Same. API and dashboard images; there is no worker image |
| 8 | Cloud database deployed | BLOCKED | No Railway account connected |
| 9 | Backend deployed | BLOCKED | Same |
| 10 | Worker deployed | BLOCKED | Same. Workers run inside the API process |
| 11 | Frontend deployed | BLOCKED | No Vercel account connected |
| 12 | Live end-to-end workflow passed | NOT TESTED | [DEPLOYED_ACCEPTANCE_REPORT](../docs/DEPLOYED_ACCEPTANCE_REPORT.md) |
| 13 | Public judge access verified | NOT TESTED | Locally, a viewer cannot send alerts, decide, benchmark or see raw alerts |
| 14 | Final ZIP validated | NOT TESTED | This file is inside the archive, so the result for the built archive is recorded in the verification file beside it |
| 15 | Video recorded and uploaded | PENDING OWNER | [VIDEO_RECORDING_GUIDE](VIDEO_RECORDING_GUIDE.md) |
| 16 | Devpost submission completed | PENDING OWNER | Text drafted in [SUBMISSION_DESCRIPTION](SUBMISSION_DESCRIPTION.md). Nothing entered |

Live model: the local `qwen2.5:7b-instruct` passed on this machine (E13, E17); the hosted demonstration will use the labelled simulator. Live intelligence: NVD and CISA KEV verified locally on `f1e8406` (E17, E18), adapters unchanged since; AbuseIPDB, VulnCheck, VirusTotal and Claude are BLOCKED for lack of credentials.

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
| Public repository | PENDING (target above) |
| CI run | NOT TESTED |
| Dashboard | NOT TESTED |
| API health | NOT TESTED |
| Video | PENDING |

## Event requirements

| Requirement on the event page | State |
|---|---|
| Working build in a live or inspectable environment | NOT TESTED hosted |
| Source code or architecture documentation | Ready; publication pending |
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
| Execution and demo | 15% | Documentation, browser tests, recording guide | **No deployment and no video yet. This is the largest gap** |

## Remaining limitations

- Not production ready; production approval was denied; no independent security review.
- The application's database password can be used to add forged ledger entries.
- The screenshots in `submission/screenshots/` were taken before the 29 December fixes.
- The hosted demonstration will use simulated intelligence and model answers.
- Full list: [LIMITATIONS_AND_DISCLOSURES](LIMITATIONS_AND_DISCLOSURES.md) and [KNOWN_LIMITATIONS](../docs/KNOWN_LIMITATIONS.md).

## Deviations from the release plan

- No separate worker service: the code has no standalone worker program, and adding one was not needed to deploy.
- Configuration is set in the platform dashboards, not in a config file: Railway has deprecated its config files.
- No CORS setting: the browser never calls the API directly.

## Checklist

Owner actions are in [FINAL_OWNER_CHECKLIST](FINAL_OWNER_CHECKLIST.md).

Release checks:

- [x] Dependency audits: no known vulnerabilities (28 December; dependencies unchanged since)
- [x] Third-party components and licences disclosed
- [ ] Publication copy rebuilt from the final commit, then secret scan and attribution audit, immediately before pushing
- [ ] `verify` workflow green on GitHub
- [ ] Hosted deployment passes `smoke_test.py`
- [ ] All links checked from a private browser window
- [ ] Video link plays without signing in
- [ ] Submitted
