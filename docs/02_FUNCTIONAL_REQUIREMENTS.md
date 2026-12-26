# 02 · Functional Requirements

| ID | Requirement | Spec |
|---|---|---|
| FR-001 | Accept Wazuh, Sigma-style and normalised JSON alerts; reject malformed or unrecognised payloads with 422 | 06 |
| FR-002 | Repeated delivery of the same alert returns the original case and creates nothing | 05 |
| FR-003 | Extract and validate IOCs: IPv4/IPv6, domain, URL, MD5/SHA1/SHA256, CVE | 07 |
| FR-004 | Classify alert family and normalised severity deterministically | 07 |
| FR-005 | Merge a near-duplicate alert (same fingerprint, open case, 10-minute window) into the existing case | 05 |
| FR-006 | Correlate cases sharing a host, user or public indicator within 24 hours | 07 |
| FR-007 | Enrich indicators only through the quota broker | 09 |
| FR-008 | Enforce per-provider rolling-window and daily limits atomically across workers | 09 |
| FR-009 | Cache evidence with TTL, digest and provenance | 09 |
| FR-010 | Report degraded sources; never turn a missing answer into a benign one | 09 |
| FR-011 | Run a persisted five-stage LangGraph workflow with schema-validated outputs | 07 |
| FR-012 | Reject verdicts citing evidence IDs that are not in the evidence pack | 07 |
| FR-013 | Skeptic receives the original alert and evidence, not only the investigator's summary | 07 |
| FR-014 | Deterministic policy gate decides closure or escalation | 07 |
| FR-015 | Append a ledger entry for every important state transition | 10 |
| FR-016 | Verify a case chain from genesis and report the first break | 10 |
| FR-017 | Replay a case from stored records without contacting providers or models | 10 |
| FR-018 | Human decisions `approve_containment`, `override_benign`, `escalate`, with actor and reason | 06 |
| FR-019 | Produce dry-run containment text with rollback; execute nothing | 07 |
| FR-020 | Expose quota and provider health | 06 |
| FR-021 | Run the labelled benchmark and store its results | 12 |
| FR-022 | Dashboard pages consume the real API, with loading, empty, error and degraded states | 11 |
| FR-023 | Feed prior analyst decisions for the same rule or family to the investigator, read-only | 07 |
| FR-024 | A crashed investigation resumes from its last checkpoint; repeated failure ends in `FAILED` | 07 |
