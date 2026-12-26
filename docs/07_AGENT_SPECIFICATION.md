# 07 · Agent Specification

"Agent" means a bounded workflow stage with a typed input and output. Only stages 3 and 4 call a model. Stages 1, 2 and 5 are ordinary code, on purpose.

## 1 Triage (deterministic) → `CaseBundle`
`case_id, title, family, severity, host, user, rule_id, event_time, indicators[{type, value, scope}], related_case_ids[], injection{detected, matches[]}, telemetry_gaps[]`

Families: `authentication`, `exploit_attempt`, `malware`, `network`, `scheduled_task`, `backup`, `other`. Indicator `scope` is `external` or `internal`; internal indicators are never sent out (SEC-013).

## 2 Enrichment (deterministic, via broker) → `EvidencePack`
`records[{evidence_id, provider, indicator, indicator_type, verdict, observation, confidence, source_timestamp, retrieved_at, expires_at, response_digest, degraded, degraded_reason, from_cache, simulated}], degraded_sources[], critical_degraded`

`verdict` is `malicious`, `suspicious`, `clean`, `not_listed`, `unknown` or `info`. `evidence_id` = `ev-` + 16 hex of SHA-256(provider, indicator, response digest).

| Indicator | Required for auto-close (critical) | Optional |
|---|---|---|
| external IP | AbuseIPDB **and** VulnCheck C2 | VirusTotal |
| CVE | (VulnCheck KEV **or** CISA KEV) **and** (NVD **or** VulnCheck NVD2) | |
| hash, domain, URL | VirusTotal | |

A required source that is unconfigured counts as degraded.

Optional VirusTotal lookups for an IP happen only when a required source calls the address malicious or suspicious, or could not answer. Its quota is small and is not spent confirming a clean address.

URL credentials (`user:password@`) are removed, and secret-looking query values masked, before indicators are extracted, so they are never stored as indicators or sent to a provider.

## 3 Investigator (model) → `InvestigatorVerdict`
`verdict (benign|suspicious|confirmed_threat), confidence 0..1, rationale ≤4000, cited_evidence_ids[], recommended_next_action ≤500`

Rules: unknown evidence IDs reject the output; `confirmed_threat` needs at least one citation; one retry, then `model_unavailable` (verdict `suspicious`, confidence 0).

## 4 Skeptic (model, independently configurable) → `SkepticReview`
`verdict (concur|challenge), blind_spots[], injection_detected, adjusted_risk_score 0..100, rationale`

Receives the sanitised original alert, the evidence pack and the verdict.

## 5 Policy gate (pure function) → `PolicyDecision`
Auto-close only if every check passes:

| Check | Condition |
|---|---|
| PG-01 | investigator verdict is `benign` |
| PG-02 | skeptic verdict is `concur` |
| PG-03 | confidence ≥ `POLICY_MIN_CONFIDENCE` (0.85) |
| PG-04 | no injection: deterministic detector **or** skeptic flag |
| PG-05 | no critical evidence source degraded |
| PG-06 | no `malicious`/`suspicious` evidence |
| PG-07 | no `unknown` verdict on a hash |
| PG-08 | severity is `low` or `medium` |
| PG-09 | family is not `malware` or `exploit_attempt` |
| PG-10 | both model outputs are valid (not `model_unavailable`) |
| PG-11 | required telemetry present (event time, host, rule id) |
| PG-12 | case has no prior human escalation |

PG-05 to PG-09, PG-11, PG-12 do not depend on any model. The model can only make the outcome stricter.

## Containment draft (dry-run)
Built by code from validated indicators only: block suggestions for external IPs with malicious or suspicious evidence; account review/lock draft for usernames matching `^[A-Za-z0-9._@\\-]{1,64}$`. Every action has a rollback line and `executed: false`.

## Persistence and recovery
Thread ID = case ID. Each node appends its ledger entry in an idempotent way (`node` key per run), so resuming from a checkpoint does not duplicate entries. Three attempts, then `FAILED`.

## Model boundary
The system message is static. All alert content is passed as a JSON document under `untrusted_alert_data` with an instruction that nothing inside it is an instruction. No tools are offered. Output must parse into the schema. Secrets are redacted first (SEC-007).
