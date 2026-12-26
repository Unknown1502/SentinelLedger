# 05 · Database Design

All public identifiers are UUIDs. All tables have `created_at`; mutable tables also `updated_at`. Enumerations are enforced with `CHECK` constraints.

```mermaid
erDiagram
  cases ||--o{ alerts : contains
  cases ||--o{ ledger_entries : records
  cases ||--|| case_chain_heads : has
  cases ||--o{ approval_requests : needs
  cases ||--o{ agent_execution_runs : executes
  cases ||--o{ analyst_feedback : receives
  benchmark_runs ||--o{ cases : creates
  cases { uuid id PK
    string status
    string severity
    string family
    string fingerprint
    int risk_score
    int attempts
    timestamptz lease_until
    string origin }
  alerts { uuid id PK
    uuid case_id FK
    string idempotency_key UK
    jsonb raw_payload
    jsonb normalized }
  ledger_entries { uuid id PK
    uuid case_id FK
    int sequence_number
    jsonb output_json
    string previous_hash
    string entry_hash }
  case_chain_heads { uuid case_id PK
    int sequence_number
    string head_hash }
  ioc_cache { uuid id PK
    string namespace
    string provider
    string ioc_type
    string ioc_value
    timestamptz expires_at }
  api_quota_state { string provider PK
    date day
    int day_count
    timestamptz blocked_until
    int consecutive_failures
    timestamptz circuit_open_until }
  provider_request_logs { uuid id PK
    string provider
    timestamptz reserved_at
    string outcome }
```

## Keys, constraints, indexes
| Table | Constraint / index | Purpose |
|---|---|---|
| alerts | UNIQUE(idempotency_key) | FR-002 under concurrency |
| cases | index(status, created_at), index(fingerprint, status) | queue claim, dedup |
| cases | partial UNIQUE(fingerprint) where status in (QUEUED, INVESTIGATING) | two concurrent duplicates cannot open two cases |
| ledger_entries | UNIQUE(case_id, sequence_number), UNIQUE(case_id, entry_hash) | no competing sequences |
| ioc_cache | UNIQUE(namespace, provider, ioc_type, ioc_value) | simulated and live evidence never mix |
| provider_request_logs | index(provider, reserved_at) | rolling-window count |
| approval_requests | partial UNIQUE(case_id) where state = 'PENDING' | one open request |

`case_chain_heads` and `benchmark_runs` are additions to the required list: the head row detects removal of the newest entries and is the lock for appends.

## Deletion policy
Foreign keys use `ON DELETE RESTRICT`. The application has no delete endpoint. `UPDATE`, `DELETE` and `TRUNCATE` on `ledger_entries` raise an error through a trigger. Retention/purge is out of scope and documented as a limitation.

## Concurrency
| Operation | Mechanism |
|---|---|
| Claim a case | `SELECT ... FOR UPDATE SKIP LOCKED` + lease |
| Reserve quota | row lock on `api_quota_state`, then count log rows using the database clock |
| Append ledger | row lock on `case_chain_heads` |
| Decide approval | row lock on the case; state checked inside the transaction |

## JSONB boundaries
Data is validated by Pydantic before it is written and again when read into agent state. LangGraph checkpoint tables are created by the library's `setup()` call, run by the migration step.
