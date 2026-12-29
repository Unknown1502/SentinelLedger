# Traceability matrix

Requirement → specification → implementation → test → evidence. Module paths are under `backend/app/` unless they start with `frontend/`, `eval/` or `scripts/`. Test paths are under `backend/tests/`. Evidence IDs are defined in [TEST_EVIDENCE](TEST_EVIDENCE.md): E1–E9 before the 2026-12-27 remediation, E10 onwards after it.

**State:** `Met` = tested and passing · `Partly` = see note · `Not met` · `Blocked`.

## Functional requirements

| ID | Spec | Implementation | Tests | Evidence | State |
|---|---|---|---|---|---|
| FR-001 | 06 | services/adapters.py | integration/test_ingestion.py::test_malformed_or_unrecognised_payloads_are_rejected | E1 | Met |
| FR-002 | 05 | services/ingestion.py | test_ingestion.py::test_concurrent_redelivery_creates_one_case; test_api.py::test_ingest_is_202_then_200_for_the_same_delivery | E1 | Met |
| FR-003 | 07 | services/ioc.py | unit/test_ioc_and_security.py::test_extracts_each_indicator_type_and_scope | E1 | Met (curated domain endings) |
| FR-004 | 07 | services/adapters.py | test_ingestion.py::test_valid_alert_creates_a_queued_case | E1 | Met |
| FR-005 | 05 | services/ingestion.py | test_ingestion.py::test_near_duplicate_merges_and_different_content_does_not | E1 | Met |
| FR-006 | 07 | agents/triage.py | integration/test_workflow.py (bundle built in every run); no dedicated assertion on related cases | E1 | Partly: correlation is implemented, not separately tested |
| FR-007 | 09 | agents/enrichment.py, broker/ | test_workflow.py::test_internal_addresses_are_never_sent_to_providers | E1 | Met |
| FR-008 | 09 | broker/quota_broker.py | integration/test_quota_broker.py::test_concurrent_reservations_never_exceed_the_limit | E1, E4 | Met |
| FR-009 | 09 | broker/quota_broker.py | test_quota_broker.py::test_cache_hit_avoids_a_second_call_and_expiry_refetches, ::test_success_returns_evidence_with_provenance | E1 | Met |
| FR-010 | 09 | broker/, agents/policy_gate.py | test_quota_broker.py::test_unusable_body_is_degraded_not_clean; test_workflow.py::test_degraded_critical_source_blocks_closure | E1 | Met |
| FR-011 | 07 | agents/graph.py, schemas.py | test_workflow.py::test_routine_job_is_closed_with_a_complete_verifiable_ledger, ::test_schema_violation_is_retried_then_recorded_as_model_unavailable | E1 | Met |
| FR-012 | 07 | agents/model_stages.py | test_workflow.py::test_fabricated_evidence_id_is_rejected | E1 | Met |
| FR-013 | 07 | agents/model_stages.py | test_workflow.py::test_secrets_are_redacted_and_alert_text_stays_in_the_data_channel, ::test_skeptic_challenge_blocks_closure | E1 | Met |
| FR-014 | 07 | agents/policy_gate.py | unit/test_policy_gate.py | E1 | Met |
| FR-015 | 10 | ledger/service.py | test_workflow.py::test_routine_job_is_closed_with_a_complete_verifiable_ledger | E1 | Met |
| FR-016 | 10 | ledger/hash_chain.py | unit/test_hash_chain.py; integration/test_ledger.py::test_tampering_is_detected | E1 | Met |
| FR-017 | 10 | cases/replay.py | test_api.py::test_replay_uses_only_stored_records | E1, E3 | Met |
| FR-018 | 06 | cases/approvals.py | test_api.py::test_approval_records_the_decision_and_executes_nothing, ::test_escalated_cases_stay_in_the_queue_until_resolved | E1, E3 | Met |
| FR-019 | 07 | agents/containment.py | test_workflow.py::test_hostile_ip_awaits_approval_with_a_dry_run_containment_draft | E1 | Met |
| FR-020 | 06 | cases/health.py | test_api.py::test_health_quota_stats_and_identity | E1, E3 | Met |
| FR-021 | 12 | services/benchmark.py, eval/run_benchmark.py | integration/test_benchmark.py | E1, E4 | Met |
| FR-022 | 11 | frontend/src/ | frontend/e2e/dashboard.spec.ts | E3 | Partly: main paths tested; loading, empty and error states are not each exercised |
| FR-023 | 07 | agents/model_stages.py | test_api.py::test_analyst_feedback_reaches_the_next_similar_investigation | E1 | Met |
| FR-024 | 07 | services/worker.py, agents/graph.py | test_workflow.py::test_crash_resumes_from_the_checkpoint_without_repeating_work, ::test_three_failures_mark_the_case_failed | E1 | Met |

## Non-functional and security requirements

| ID | Implementation | Tests | Evidence | State |
|---|---|---|---|---|
| NFR-001 | api/routes.py, services/worker.py | test_api.py::test_ingest_is_202_then_200_for_the_same_delivery (runs with the worker off) | E1 | Met |
| NFR-002 | db/, services/worker.py | test_workflow.py::test_crash_resumes_from_the_checkpoint_without_repeating_work | E1 | Met (crash simulated in-process) |
| NFR-003 | broker/quota_broker.py | test_quota_broker.py::test_timeouts_and_5xx_are_retried_twice_then_degrade | E1 | Met for provider calls |
| NFR-004 | logging_setup.py | security/test_api_security.py::test_logs_hold_no_tokens_or_alert_content | E1, E8 | Met |
| NFR-005 | backend/alembic/ | clean migrate, down, up; `alembic check` | E5 | Met |
| NFR-006 | requirements.lock, package-lock.json | lockfile installs | E7 | Met (base images not pinned by digest) |
| NFR-007 | docker-compose.yml | `docker compose config` only | E6 | **Blocked** |
| NFR-008 | cases/queries.py | test_api.py::test_case_list_is_paginated_and_filterable | E1 | Met |
| SEC-001 | api/auth.py | test_api_security.py::test_every_api_route_requires_a_token | E1 | Met |
| SEC-002 | api/auth.py, routes.py | ::test_role_matrix, ::test_only_analysts_and_admins_can_decide | E1 | Met |
| SEC-003 | config.py | ::test_weak_or_missing_tokens_stop_startup | E1 | Met |
| SEC-004 | security/limits.py, api/middleware.py | ::test_oversized_bodies_are_refused_with_or_without_a_length_header, ::test_malformed_input_is_a_clean_client_error | E1 | Met |
| SEC-005 | services/llm.py | unit/test_llm.py::test_anthropic_requests_structured_output_with_fallbacks_and_no_tools | E1 | Met |
| SEC-006 | agents/policy_gate.py | unit/test_policy_gate.py::test_extra_model_fields_cannot_open_the_gate | E1 | Met |
| SEC-007 | security/redaction.py | unit/test_ioc_and_security.py::test_secrets_are_redacted_and_other_text_kept | E1 | Met for recognised patterns |
| SEC-008 | broker/providers/base.py | unit/test_providers.py | E1 | Met |
| SEC-009 | alembic 0002 | integration/test_ledger.py::test_application_cannot_change_the_ledger | E1 | Met (not against a superuser) |
| SEC-010 | config.py | test_api_security.py::test_production_refuses_simulators_and_failure_switches | E1 | Met |
| SEC-011 | frontend/src/app/api/session | dashboard.spec.ts (cookie HttpOnly, empty `document.cookie`) | E3 | Met |
| SEC-012 | api/auth.py | ::test_each_token_is_rate_limited, ::test_token_guessing_is_throttled | E1 | Met (per process) |
| SEC-013 | agents/enrichment.py, services/ioc.py | test_workflow.py::test_internal_addresses_are_never_sent_to_providers | E1 | Met |

## Closure safety, added by the 2026-12-27 remediation

| ID | Requirement | Implementation | Tests | Evidence | State |
|---|---|---|---|---|---|
| CL-01 | Three-state content assessment; only verified content is `clean` | security/content.py | unit/test_content_assessment.py | E12 | Met |
| CL-02 | Unknown, failed, unavailable or suspected assessments never close | agents/policy_gate.py (PG-04, PG-13) | unit/test_policy_gate.py; test_workflow.py::test_an_unusable_review_is_an_unknown_assessment | E12 | Met |
| CL-03 | No benchmark injection sample closes, even with both models fooled | the above | security/test_adversarial.py (all five samples, plus placements and routine-value controls) | E11, E12 | Met |
| CL-04 | A missing gate input never permits closure | agents/policy_gate.py | test_policy_gate.py::test_a_missing_input_never_permits_closure, ::test_a_missing_model_field_never_permits_closure | E12 | Met |
| CL-05 | No closure without a policy decision or analyst override | alembic 0003 | security/test_closure_paths.py::test_the_database_refuses_a_closure_without_a_record | E12 | Met (not against a database administrator) |
| CL-06 | Unauthorised override changes nothing | api/auth.py, routes.py | ::test_an_unauthorised_override_changes_nothing | E12 | Met |
| CL-07 | Concurrent decisions record exactly one | cases/approvals.py | ::test_concurrent_decisions_record_exactly_one | E12 | Met |
| CL-08 | Insufficient confidence, missing evidence, skeptic challenge, degraded source block closure | agents/policy_gate.py | test_workflow.py::test_insufficient_confidence_blocks_closure, ::test_an_indicator_nobody_has_evidence_on_blocks_closure, ::test_skeptic_challenge_blocks_closure, ::test_degraded_critical_source_blocks_closure | E12 | Met |
| CL-09 | Alerts that differ are not merged | services/ingestion.py | test_ingestion.py::test_alerts_that_differ_beyond_the_title_cut_are_not_merged | E12 | Met |
| CL-10 | Replay does not judge an old decision by new rules | cases/replay.py | test_api.py::test_replay_does_not_judge_an_older_policy_by_the_current_one | E12 | Met (test written before the code, not seen failing) |

## Mandatory scenarios

| ID | Scenario | Test | State |
|---|---|---|---|
| TEST-001 | Valid ingest | test_ingestion.py::test_valid_alert_creates_a_queued_case | Pass |
| TEST-002 | Invalid rejected | test_ingestion.py::test_malformed_or_unrecognised_payloads_are_rejected | Pass |
| TEST-003 | Duplicate delivery | test_ingestion.py::test_concurrent_redelivery_creates_one_case | Pass |
| TEST-004 | IOC extraction | test_ioc_and_security.py::test_extracts_each_indicator_type_and_scope | Pass |
| TEST-005 | Provider success | test_quota_broker.py::test_success_returns_evidence_with_provenance | Pass |
| TEST-006 | Timeout | test_quota_broker.py::test_timeouts_and_5xx_are_retried_twice_then_degrade | Pass |
| TEST-007 | 429 | test_quota_broker.py::test_429_is_not_retried_and_retry_after_blocks_later_calls | Pass |
| TEST-008 | 5xx | test_quota_broker.py::test_timeouts_and_5xx_are_retried_twice_then_degrade | Pass |
| TEST-009 | Cache hit | test_quota_broker.py::test_cache_hit_avoids_a_second_call_and_expiry_refetches | Pass |
| TEST-010 | Cache expiry | same test | Pass |
| TEST-011 | Concurrent quota | test_quota_broker.py::test_concurrent_reservations_never_exceed_the_limit | Pass |
| TEST-012 | Schema validation | test_workflow.py::test_schema_violation_is_retried_then_recorded_as_model_unavailable | Pass |
| TEST-013 | Fabricated evidence ID | test_workflow.py::test_fabricated_evidence_id_is_rejected | Pass |
| TEST-014 | Injection in User-Agent | test_ioc_and_security.py::test_injection_in_user_agent_is_detected | Pass |
| TEST-015 | Injection in command line | test_ioc_and_security.py::test_injection_in_command_line_survives_zero_width_and_base64 | Pass |
| TEST-016 | Skeptic challenge | test_workflow.py::test_skeptic_challenge_blocks_closure | Pass |
| TEST-017 | Critical degradation | test_workflow.py::test_degraded_critical_source_blocks_closure | Pass |
| TEST-018 | Auto-close eligible | test_policy_gate.py::test_all_checks_pass_allows_auto_close | Pass |
| TEST-019 | Auto-close denied | test_policy_gate.py::test_each_failed_check_denies_auto_close | Pass |
| TEST-020 | Approval | test_api.py::test_approval_records_the_decision_and_executes_nothing | Pass |
| TEST-021 | Unauthorised approval | test_api_security.py::test_only_analysts_and_admins_can_decide | Pass |
| TEST-022 | Verification | test_ledger.py::test_chain_survives_a_database_round_trip | Pass |
| TEST-023 | Tampering | test_ledger.py::test_tampering_is_detected | Pass |
| TEST-024 | Concurrent append | test_ledger.py::test_concurrent_appends_are_gap_free | Pass |
| TEST-025 | Replay | test_api.py::test_replay_uses_only_stored_records | Pass |
| TEST-026 | Frontend and backend | frontend/e2e/dashboard.spec.ts | Pass |
| TEST-027 | Six-alert demonstration | e2e/test_demo.py | Pass |

## Acceptance criteria

| ID | Evidence | State |
|---|---|---|
| AC-01 | E5 | Met |
| AC-02 | E1, E7 | Met |
| AC-03 | E1 | Met |
| AC-04 | E1 | Met |
| AC-05 | E1 | Met |
| AC-06 | E4, E11, E12, E13 | Met since `2ee3231` for approved rules (E12). **Was not met before**: BM-24 closed (E4, E11) |
| AC-07 | E1 | Met |
| AC-08 | E1 | Met |
| AC-09 | E1 | Met |
| AC-10 | E3 | Met |
| AC-11 | E6 | **Met in CI** on 30 December (TEST_EVIDENCE E21); blocked on the development machine |
| AC-12 | E2 | NVD, CISA KEV and local model verified; AbuseIPDB, VulnCheck, VirusTotal and Claude **blocked** |
