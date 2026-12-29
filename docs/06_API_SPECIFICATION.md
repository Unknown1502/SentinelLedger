# 06 · API Specification

Base path `/api/v1`. Auth: `Authorization: Bearer <token>`. Every response carries `X-Request-ID`. OpenAPI is served at `/openapi.json`.

Error shape:
```json
{"error": {"code": "validation_error", "message": "...", "request_id": "..."}}
```

| ID | Method and path | Role | Success | Errors |
|---|---|---|---|---|
| API-001 | `POST /ingest` | ingest, admin | 202 new, 200 duplicate delivery | 401, 403, 409, 413, 422, 429 |
| API-002 | `GET /cases?status=&origin=&limit=&offset=` | viewer+ | 200 page | 401 |
| API-003 | `GET /cases/{id}` | viewer+ | 200 detail (raw payload for analyst+ only) | 404 |
| API-004 | `GET /cases/{id}/ledger` | viewer+ | 200 entries | 404 |
| API-005 | `GET /cases/{id}/verify-chain` | viewer+ | 200 verification | 404 |
| API-006 | `GET /cases/{id}/replay` | viewer+ | 200 reconstructed investigation | 404, 409 broken chain |
| API-007 | `POST /cases/{id}/approve` | analyst, admin | 200 | 403, 404, 409 wrong state, 422 |
| API-008 | `GET /quota-health` | viewer+ | 200 | |
| API-009 | `GET /providers/health` | viewer+ | 200 | |
| API-010 | `POST /benchmark/run` (optional body `{"models": "simulator" or "configured"}`) | admin; disabled in production | 202 | 403, 409 already running |
| API-011 | `GET /benchmark/{run_id}` | viewer+ | 200 | 404 |
| API-012 | `GET /stats` | viewer+ | 200 command-centre aggregates | |
| API-013 | `GET /approvals` | viewer+ | 200 pending queue: `items` (at most 200, highest severity and oldest first) and `total` waiting | |
| API-014 | `GET /me` | any token | 200 actor and role | 401 |
| API-015 | `GET /benchmark` | viewer+ | 200 ten newest runs | |

API-005 and API-006 report `records_match` and `mismatches`, and API-003 `record_mismatches`: what is stored for the case but no longer agrees with its ledger (see [10](10_DECISION_LEDGER_SPEC.md)). An empty list means they agree.

## Ingest request
```json
{"source": "wazuh", "alert": { }}
```
`source` is `wazuh`, `sigma` or `generic`. Optional header `Idempotency-Key` (8-128 chars). The stored key is `origin:run:source:` followed by the header or, without one, a digest of the canonical payload. A repeat of the same payload returns the original case with 200; the same header with a different payload is refused with 409.

Generic alert:
```json
{"event_id": "string", "timestamp": "RFC3339", "title": "string", "severity": "low|medium|high|critical",
 "host": "string", "user": "string", "rule_id": "string", "fields": {"any": "json"}}
```
Required: `timestamp`, `title`, `severity`. Wazuh requires `timestamp` and `rule.{id,level,description}`. Sigma-style requires `timestamp`, `title`, `level`.

Response:
```json
{"case_id": "uuid", "alert_id": "uuid", "status": "QUEUED", "duplicate": false, "merged": false}
```

## Approval request
```json
{"decision": "approve_containment|override_benign|escalate", "reason": "10-2000 chars"}
```
Control characters are removed from `reason` before its length is checked.

## Verification response
```json
{"valid": true, "broken_at_sequence": null, "expected_hash": null, "actual_hash": null,
 "verified_entries": 7, "chain_head": "hex"}
```
