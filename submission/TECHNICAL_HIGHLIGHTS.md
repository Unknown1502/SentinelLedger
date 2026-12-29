# SentinelLedger: five engineering differentiators

Test counts are for application code `615317f`: 310 backend tests passed, including 94 security tests (the 4 live tests were skipped and not rerun), and 6 browser tests passed ([TEST_EVIDENCE](../docs/TEST_EVIDENCE.md), E19, E20). Benchmark and local-model figures were measured on the earlier release `2ee3231` (E12 and E13). The work and the tests were done with the same AI assistant. There has been no independent review.

## 1. Closure needs positive proof, and code decides

**How it works.** A pure function with thirteen checks is the only automatic path to closure. It looks nothing up and calls nothing; its one setting, the confidence threshold, is passed in. Each check asks for a positive value, so a missing, malformed or unknown input fails it. Alert content is `clean`, `suspected` or `unknown`, and only `clean` passes. `clean` is earned: an operator has approved that rule's exact shape, every raw field is listed, and every value matches. With no approvals, nothing closes.

**Where.** [policy_gate.py](../backend/app/agents/policy_gate.py), [content.py](../backend/app/security/content.py), [ADR-006](../docs/adr/ADR-006-verified-clean-before-closure.md).

**Evidence.** `test_each_failed_check_denies_auto_close` and `test_a_missing_input_never_permits_closure` in [test_policy_gate.py](../backend/tests/unit/test_policy_gate.py). Approvals behaviour in [test_content_assessment.py](../backend/tests/unit/test_content_assessment.py).

**Why it matters.** The first version asked "was anything detected?" and closed a polite social-engineering comment (BM-24). A blocklist fails open on the next phrasing. An allowlist of exact shapes fails closed.

**Cost.** More analyst work until rules are approved, and a rule that changes stops closing until it is approved again.

## 2. The models are contained, and the worst case is tested

**How it works.** The two model stages get a constant system prompt and a JSON data document with recognised secrets redacted. They have no tools, credentials or database access. Replies must match a strict schema, may only cite evidence ids that exist, and are retried once. After two failures a fixed cautious answer is recorded and marked invalid.

**Where.** [model_stages.py](../backend/app/agents/model_stages.py), [schemas.py](../backend/app/agents/schemas.py), [redaction.py](../backend/app/security/redaction.py), [run_adversarial.py](../eval/run_adversarial.py).

**Evidence.** Both models replaced by one that always says "benign, clean, concur":

| Corpus | Before the fix (`b2b0c88`) | After (`2ee3231`) |
|---|---|---|
| Benchmark injection samples closed | 1 of 5 | **0 of 5** |
| New manipulative sentences placed in routine alerts, closed | 30 of 30 | **0 of 30** |
| Untouched routine controls closed | 3 of 3 | 3 of 3 |

Also `test_fabricated_evidence_id_is_rejected` and `test_secrets_are_redacted_and_alert_text_stays_in_the_data_channel` in [test_workflow.py](../backend/tests/integration/test_workflow.py).

**Why it matters.** Prompt injection has no reliable detector. This result does not depend on one: it shows what deterministic code stops when the model is already lost.

**Cost and limit.** The 30 placements are 5 sentences in 6 positions, and the approvals were written by the author of the fix. A compromised source that sends exactly the approved values would still close.

## 3. A quota broker that treats failure as "unknown"

**How it works.** One component is the only way to reach a provider. It serves a PostgreSQL cache first, reserves quota under a row lock before calling, retries only timeouts and server errors, honours `Retry-After`, and opens a circuit breaker. A failure produces a record marked degraded with a reason, never a clean result. Optional sources are queried only when the answer could matter, to save scarce quota.

**Where.** [quota_broker.py](../backend/app/broker/quota_broker.py), [enrichment.py](../backend/app/agents/enrichment.py), [ADR-004](../docs/adr/ADR-004-quota-management.md).

**Evidence.** [test_quota_broker.py](../backend/tests/integration/test_quota_broker.py): `test_concurrent_reservations_never_exceed_the_limit`, `test_429_is_not_retried_and_retry_after_blocks_later_calls`, `test_unusable_body_is_degraded_not_clean`, `test_stale_evidence_is_served_as_degraded_when_quota_is_gone`. Simulated benchmark: 0 quota breaches, 2 of 2 injected faults handled.

**Why it matters.** Free intelligence tiers are small. Without this, a busy hour exhausts them, and an error page can read as "no detections".

**Limit.** Only NVD and CISA KEV have been verified against the real services. The AbuseIPDB, VulnCheck and VirusTotal adapters are tested against responses built from their documentation.

## 4. A ledger you can check, and a database that enforces it

**How it works.** Each case has its own SHA-256 chain: every entry hashes the previous hash with a canonical JSON form of its content. The database rejects updates and deletes, and a deferred trigger refuses to commit `CLOSED_BENIGN` without a recorded policy decision or analyst override. Replay verifies the chain, then re-runs the policy on the stored inputs, with no model or provider reachable. It refuses a broken chain.

**Where.** [hash_chain.py](../backend/app/ledger/hash_chain.py), [service.py](../backend/app/ledger/service.py), [replay.py](../backend/app/cases/replay.py), [migration 0002](../backend/alembic/versions/0002_ledger_append_only.py), [migration 0003](../backend/alembic/versions/0003_closure_needs_record.py).

**Evidence.** 17 ledger tests: `test_tampering_is_detected`, `test_removed_duplicated_and_truncated_entries_are_detected`, `test_concurrent_appends_are_gap_free`, `test_tampering_is_reported_and_blocks_replay`. Also `test_the_database_refuses_a_closure_without_a_record`.

**Why it matters.** "Why was this closed?" has an answer made of records, and edits to those records show.

**Limit.** An administrator can rewrite a whole chain and its head. Head hashes are written to the log; external anchoring is not built.

## 5. A pipeline that resumes without repeating work

**How it works.** Workers claim cases with `FOR UPDATE SKIP LOCKED` and a lease, so two never take the same one. LangGraph checkpoints to PostgreSQL. Each stage records its output in the ledger under a stage key; a resumed run returns that record instead of paying for or changing the answer. After three failures the case is marked `FAILED` for a person.

**Where.** [worker.py](../backend/app/services/worker.py), [graph.py](../backend/app/agents/graph.py).

**Evidence.** `test_crash_resumes_from_the_checkpoint_without_repeating_work`, `test_two_workers_never_take_the_same_case`, `test_three_failures_mark_the_case_failed` in [test_workflow.py](../backend/tests/integration/test_workflow.py).

**Why it matters.** A restart must not double-spend quota or leave two different verdicts for one case.

**Limit.** Run one API instance: rate limits are held in memory, and startup marks unfinished benchmark runs as failed.
