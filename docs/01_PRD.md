# 01 · Product Requirements

## Primary user journey
1. A SIEM posts an alert to `POST /api/v1/ingest`.
2. The service validates, normalises, deduplicates and opens a case.
3. A background worker runs triage, enrichment, investigation, skeptic review and the policy gate.
4. The case is either closed as benign (all checks pass) or placed in the approval queue with reasons.
5. An analyst approves the dry-run containment, overrides as benign, or escalates.
6. Anyone with access can verify the case's hash chain and replay it from stored records.

## Scope by priority
| Priority | Capability |
|---|---|
| Must | Ingestion, idempotency, IOC extraction, quota broker + cache, five-stage workflow, policy gate, ledger + verify, approvals with roles, dashboard, tests |
| Should | Replay view, benchmark runner, provider health, Docker Compose |
| Could | External anchoring of chain heads, feedback similarity search |
| Won't (this release) | Live containment, multi-tenancy, pgvector, Redis |

## Success measures
| Measure | Target |
|---|---|
| Injection test cases auto-closed | 0 |
| Labelled malicious cases auto-closed | 0 |
| Quota limit breaches under concurrent load | 0 |
| Accepted alerts left without a final or waiting state | 0 |
| Tampered ledger detected | 100% of tamper tests |

## Dependencies
PostgreSQL 16+. Optional: an LLM endpoint (Anthropic or OpenAI-compatible), AbuseIPDB, VulnCheck, NVD and VirusTotal credentials. Without them the system runs in a clearly reported degraded mode and sends cases to humans.

## Release constraints
Built during the hackathon window (deadline 31 December 2026). Third-party components are listed in `README.md`.
