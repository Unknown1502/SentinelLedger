# Final release report

As of 29 December 2026. **Not ready to submit:** the source is not published, nothing is deployed and there is no video.

Deadline: **31 December 2026, 10:15 EST (20:45 IST)**, confirmed on the [event page](https://zyrelyx-global-ai-hackathon.devpost.com/). Judging 1 to 8 January 2027.

States: **PASS** (run and passed), **FAIL** (run and failed), **BLOCKED** (needs an account, credential or machine), **PENDING OWNER** (needs the owner's decision or action), **NOT TESTED**.

## Dashboard

| # | Item | State | Evidence or what is missing |
|---|---|---|---|
| 1 | Source publication | PENDING OWNER | Needs approval and a GitHub sign-in. Target: `https://github.com/Unknown1502/SentinelLedger`, public and empty when checked on 29 December |
| 2 | GitHub CI (`verify`) | NOT TESTED | Runs on the first push |
| 3 | Linux execution | NOT TESTED | Same |
| 4 | Docker build (API and dashboard images; there is no worker image) | NOT TESTED | Same |
| 5 | Hosted PostgreSQL | BLOCKED | No Railway account connected |
| 6 | Backend deployment | BLOCKED | Same |
| 7 | Worker deployment | BLOCKED | Same. Workers run inside the API process |
| 8 | Frontend deployment | BLOCKED | No Vercel account connected |
| 9 | Live model | PASS locally, NOT TESTED hosted | Local `qwen2.5:7b-instruct` (E13, E17). The hosted demo uses the labelled simulator. Claude: BLOCKED, no key |
| 10 | Live threat intelligence | PASS for NVD and CISA KEV | Verified locally on `f1e8406` (E17, E18); the provider adapters are unchanged since. AbuseIPDB, VulnCheck, VirusTotal: BLOCKED, no credentials |
| 11 | Judge access | PASS locally, NOT TESTED hosted | A viewer cannot send alerts, decide, benchmark or see raw alerts |
| 12 | Deployed end-to-end acceptance | NOT TESTED | [DEPLOYED_ACCEPTANCE_REPORT](../docs/DEPLOYED_ACCEPTANCE_REPORT.md) |
| 13 | Video | PENDING OWNER | [VIDEO_RECORDING_GUIDE](VIDEO_RECORDING_GUIDE.md) |
| 14 | Source ZIP | PASS locally | Every file is checked against the commit; an extracted copy of this code passed 308 tests and built the dashboard (29 December). Name and SHA-256 are kept beside the archive. Rebuild after any later commit |
| 15 | Licence | PENDING OWNER | None in the repository. Apache-2.0 is suggested for its explicit patent grant |
| 16 | Eligibility | PENDING OWNER | Students only, of legal age, at most four, one entry each |
| 17 | Devpost submission | PENDING OWNER | Text drafted in [SUBMISSION_DESCRIPTION](SUBMISSION_DESCRIPTION.md). Nothing entered |

## Source

| Commit | What it is |
|---|---|
| `f1e8406` | Code that passed the local model, live source and database acceptance runs (E17, E18) |
| `7ddee48`, `681b651`, `615317f` | Fixes after the audit (E19). `615317f` is the current code |

Commits after `615317f` change documents only. Published commits have different identifiers; the table is in [PROVENANCE](../PROVENANCE.md).

## Verification on `615317f` (29 December, Windows)

| Check | Result |
|---|---|
| Backend tests, on a scratch PostgreSQL 17 and on the existing 17.7 server's test database | 308 passed, 4 live tests skipped, on both |
| CI stack job rehearsed without Docker, including restart and re-verification | 7 of 7 steps, 6 of 6 browser tests |

Details: [TEST_EVIDENCE](../docs/TEST_EVIDENCE.md) E19.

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
