# SentinelLedger: limitations and disclosures

Status on 2026-12-29, source commit `f1e8406`; local-model figures were measured on `2ee3231`. The full list is [KNOWN_LIMITATIONS](../docs/KNOWN_LIMITATIONS.md).

## Production approval: denied

The release review concluded that SentinelLedger is **not approved for production use**. It is suitable as a demonstration in simulated mode, with the disclosures below.

## No independent security review

The code, the tests, the fixes and the release review were all produced with the same AI assistant (Claude Code). That is self-review. No outside person or service has audited the code, and no penetration test has been done.

## What is simulated in the demonstration

| Component | In the demo | What that means |
|---|---|---|
| Threat intelligence | Simulator with a fixed list of known-bad values | Records are tagged `SIMULATED`. They say nothing about real reputation |
| Investigator and skeptic | A fixed rule table | It measures the pipeline, not model judgement. The simulated skeptic copies the pattern detector, so it is **not** an independent second opinion |
| VirusTotal rate limit | A switch (`SIMULATE_VT_429`) makes every call return 429 | A deliberate fault for the degraded-evidence scenario |
| Containment | Drafted and approved, never executed | There is no code that acts on any system |

The pipeline, policy gate, broker, database, ledger, API and dashboard are the real code. Production mode refuses to start with simulators or the failure switch.

## Integrations

| Integration | State |
|---|---|
| NVD 2.0 | Verified against the live service |
| CISA KEV | Verified against the live service |
| Ollama, `qwen2.5:7b-instruct` | Verified on this machine |
| AbuseIPDB | **Blocked**: no key |
| VulnCheck KEV, NVD2, C2 | **Blocked**: no token. Response formats of NVD2 and C2 have not been checked against a live account |
| VirusTotal | **Blocked**: no key. Off by default: its public API has usage restrictions |
| Claude (Anthropic API) | **Blocked**: no credentials |

A consequence: in live mode today, without AbuseIPDB and VulnCheck credentials, **no alert with an external IP address can close automatically**, and without VirusTotal no alert with a recognised hash, domain or URL can. Reading the code, the same holds for CVEs: the unconfigured VulnCheck lookups are recorded as `unknown`, which fails check PG-07 even when NVD and CISA KEV answer. A live CVE alert on 29 December did fail PG-07 this way, along with other checks.

## Local model on CPU

Measured on an Intel i5-1135G7 laptop, 19.7 GB RAM, no GPU used:

| Measure | Result |
|---|---|
| Latency per alert, median / p95 | 134.8 s / 651.1 s |
| Routine alerts sent to a person | 9 of 10 |
| Cases closed automatically, of 30 | 1 |
| Injection cases closed | 0 of 5 |
| Reviewer calls over the default 90 s timeout | 16 of 30 (the run used 300 s) |
| Free RAM, lowest observed | 0.24 GB |

The model is not a dependable injection detector: on one sample (BM-23) it rated the content `clean`. The safety result comes from the deterministic checks. The usefulness of this particular model and machine is low.

## Docker and Linux: run in CI only

The [`verify` workflow passed](https://github.com/Unknown1502/SentinelLedger/actions/runs/52599211069) on GitHub's `ubuntu-24.04` runner on 30 December 2026: the images were built, `docker compose up` started the stack in demo mode with the API as the restricted role, the end-to-end check and 6 browser tests passed, stored cases verified again after an API restart, and the backend tests passed on Linux (310 passed, 4 skipped).

The development machine cannot run Docker (WSL 2 is not supported on its configuration). The containers have not been run anywhere else, or with a real model or a live provider.

## Benchmark

31 hand-written alerts. The automatic-closure approvals used by the benchmark were written by the author of the fix, next to the dataset, knowing the attacks. The results show that the mechanism holds for these inputs. They do not predict accuracy, or how much real traffic could be closed.

## Design limits

- A database administrator can rewrite a whole hash chain and its head. External anchoring is not built.
- Someone who holds the application's database password cannot alter or remove ledger entries, but can add new ones, such as an approval nobody gave. Such a case verifies.
- The compose file and a hosted deployment run the service as a restricted database role created by [deploy/provision_db.py](../deploy/provision_db.py). This was tested on Windows, in CI and on the hosted Render database.
- An analyst can override and close any open case. There is no second approver.
- Tokens are long-lived; there is no per-user sign-in or multi-factor authentication.
- No TLS; put a reverse proxy in front.
- One API instance only. Rate limits are held in memory.
- The dashboard cannot submit an alert or search cases.
- Redaction is pattern-based and can miss secrets. Raw alerts are stored unredacted, as evidence.
- No retention or erasure mechanism, no metrics endpoint.
- Not built: live containment, multi-tenancy, vector search, external chain anchoring.

## Authorship and third-party components

The code and documents were written with AI assistance (Claude Code). All dependencies are installed from public registries; no third-party source code is copied into the repository. The list, with licences, is in [THIRD_PARTY_NOTICES](../THIRD_PARTY_NOTICES.md).

This product uses data from the NVD API but is not endorsed or certified by the NVD.
