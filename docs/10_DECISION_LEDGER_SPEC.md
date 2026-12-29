# 10 · Decision Ledger Specification

## Hashed payload
`entry_payload` contains exactly: `id, case_id, sequence_number, agent_name, action_type, input_digest, output_json, evidence_refs, latency_ms, token_cost_usd, created_at`.

Each row also has a `node_key`, used only to make a repeated workflow step idempotent. It is **not** part of the hash, so editing it is not detected; it carries no evidence.

`entry_hash = SHA256(previous_hash + ":" + canonical_json(entry_payload))`. Genesis `previous_hash` is 64 zeros.

## Canonical JSON
- UTF-8, keys sorted, separators `,` and `:`, no ASCII escaping.
- Strings are Unicode NFC; `U+0000` and unpaired surrogates are removed.
- Floats are converted to decimal strings with 6 places **before storage**, so the database round trip cannot change them. Non-finite numbers are rejected.
- `null` is kept.
- `created_at`: UTC, `YYYY-MM-DDTHH:MM:SS.ffffffZ`.
- `token_cost_usd`: string with 6 decimals, or `null` when the price is unknown.

## Append
1. Lock the case's `case_chain_heads` row (`FOR UPDATE`).
2. `sequence = head.sequence + 1`, `previous = head.hash`.
3. Insert the entry and update the head in the same transaction as the state change it records.

## Verification
```mermaid
flowchart TD
  S[load entries ordered by sequence + head row] --> L{next entry}
  L --> A{sequence == expected?} -->|no| X[invalid at expected sequence]
  A -->|yes| B{previous_hash == running?} -->|no| X
  B -->|yes| C{recomputed == entry_hash?} -->|no| X
  C -->|yes| L
  L -->|none left| H{head seq and hash match?}
  H -->|no| X
  H -->|yes| V[valid]
```
Result: `valid, broken_at_sequence, expected_hash, actual_hash, verified_entries, chain_head, records_match, mismatches`.

## Records shown against the ledger
The dashboard reads cases, alerts and decisions from ordinary tables, which the application role may update. Verification, replay and the case page therefore compare them with the ledger (`app/cases/consistency.py`): each stored alert against the digest recorded when it arrived, the case summary and indicators, the investigation record, verdict and risk, the status, and the analyst decisions. `records_match` is false and `mismatches` names what differs. This detects the difference; it does not prevent the write. Not compared: workflow bookkeeping (attempts, lease, last error) and the quota, cache and request-log tables.

## Trust boundary
The chain detects edits, removals, reordering and truncation by anyone who cannot also rewrite every later hash and the head row. A database administrator can do exactly that. It also does not detect entries added by someone who holds the application's database role, or by a compromised application: they can append a well-formed entry (for example an approval nobody gave), write matching rows, and the case verifies (demonstrated on 29 December). Each appended head hash is also written to the application log, which is a weak external copy if logs are shipped elsewhere. Periodic signing or publishing of heads is future work.

## Replay and re-evaluation
| Mode | Uses | Contacts providers/models |
|---|---|---|
| Historical replay | stored ledger outputs; re-runs the policy function on stored inputs and reports whether it agrees. A decision made under another policy version is not re-run | no |
| New investigation | a new alert | yes |
| Re-evaluation | not implemented in this release | - |
