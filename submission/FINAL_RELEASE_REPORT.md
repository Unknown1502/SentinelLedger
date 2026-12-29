# Final release report

As of 29 December 2026. **Not ready to submit:** no public repository, deployment or video exists yet.

Deadline: **31 December 2026, 10:15 EST (20:45 IST)**.

| # | Item | Status |
|---|---|---|
| 1 | Source revision | Release code `f1e8406`; documents and evidence in the commit after it. Local only, not published |
| 2 | Public repository URL | **PENDING** |
| 3 | Live dashboard URL | **PENDING** |
| 4 | Backend health URL | **PENDING** |
| 5 | Deployment platform | Planned: Vercel (dashboard), Railway (API, workers, PostgreSQL). [Steps](../deploy/DEPLOY.md) |
| 6 | Database migration | Passed locally (new PostgreSQL 17 database to `0003`, owner not a superuser, restricted role). Hosted: **PENDING** |
| 7 | Workers | Passed locally. They run inside the API process. Hosted: **PENDING** |
| 8 | End-to-end demonstration | Passed locally on `f1e8406`: alert to replay with the local model and live NVD and CISA KEV (21 of 21), 6 browser tests, the demo script's claims (9 of 9). `smoke_test.py` was last run on 28 December, before the fixes. Hosted: **PENDING** |
| 9 | Test evidence | 299 backend tests passed, 4 live tests skipped; 6 browser tests passed. [TEST_EVIDENCE](../docs/TEST_EVIDENCE.md) E17; audit in E16 and the [acceptance report](../docs/END_TO_END_ACCEPTANCE_REPORT.md) (classification: integrated local demo) |
| 10 | Walkthrough video | **PENDING** |
| 11 | Devpost fields | Text drafted, see below. Nothing entered or submitted |
| 12 | Limitations | See below |
| 13 | Eligibility and release checklist | See below |

## Devpost fields

| Field | Status |
|---|---|
| Name, tagline, problem, solution, features, technology, innovation | Drafted in [SUBMISSION_DESCRIPTION](SUBMISSION_DESCRIPTION.md) |
| Architecture summary and setup documentation | [ARCHITECTURE_PRESENTATION](ARCHITECTURE_PRESENTATION.md), [README](../README.md), [DEPLOY](../deploy/DEPLOY.md) |
| Third-party disclosure | [THIRD_PARTY_NOTICES](../THIRD_PARTY_NOTICES.md), [PROVENANCE](../PROVENANCE.md) |
| Repository, live build, video | **PENDING** |
| Team members | **PENDING** |

## Deviations from the release plan

- No separate worker service: the code has no standalone worker program, and adding one was not needed to deploy.
- Configuration is set in the Railway dashboard, not in a config file: Railway has deprecated its config files.
- No CORS setting: the browser never calls the API directly.

## Remaining limitations

- Not production ready; production approval was denied; no independent security review.
- The application's database password can be used to add forged ledger entries; the dashboard cannot submit or search alerts.
- The screenshots in `submission/screenshots/` were taken before the 29 December fixes.
- Docker and Linux: **not verified**. The `verify` workflow has been written and has never run.
- AbuseIPDB, VulnCheck, VirusTotal and Claude: blocked, no credentials.
- The hosted demonstration will use simulated intelligence and model answers.
- Rate limits are per process, so one API instance only.
- Railway's own domain and Vercel provide HTTPS; the database's public proxy was not reviewed for TLS settings.
- Full list: [LIMITATIONS_AND_DISCLOSURES](LIMITATIONS_AND_DISCLOSURES.md).

## Checklist

Owner actions that nobody else can do:

- [ ] Confirm the GitHub account to publish under. The public commits carry the name and address already in the working repository (authorised 29 December); if GitHub refuses the push because of email privacy protection, stop and decide before changing anything
- [ ] Choose the repository name, and a licence or none
- [ ] Sign in to GitHub, Railway and Vercel
- [ ] Confirm that every team member is a student, at most four, on this entry only, and listed on Devpost
- [ ] Register for the hackathon on Devpost
- [ ] Record and upload the video ([plan](DEMO_CHECKLIST.md#recording-the-walkthrough-video))

Release checks:

- [x] Dependency audits: no known vulnerabilities (28 December; dependencies unchanged since)
- [x] Secret and private-detail scan of the working tree and of the publication preview (29 December)
- [x] Attribution audit of the publication preview: no assistant identity or co-author line
- [x] Third-party components and licences disclosed
- [ ] Publication copy rebuilt from the final commit with the authorised identity, and audited again, immediately before pushing
- [ ] `verify` workflow green on GitHub
- [ ] Hosted deployment passes `smoke_test.py`
- [ ] All links checked from a private browser window
- [ ] Video link plays without signing in
- [ ] Submitted
