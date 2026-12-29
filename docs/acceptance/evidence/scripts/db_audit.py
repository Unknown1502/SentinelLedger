"""Read-only inspection of a SentinelLedger database. Imports nothing from the application.

    python db_audit.py <libpq dsn>
"""
import hashlib
import json
import sys
from datetime import timezone

import psycopg
from psycopg.rows import dict_row

FIELDS = ("id", "case_id", "sequence_number", "agent_name", "action_type", "input_digest", "output_json",
          "evidence_refs", "latency_ms", "token_cost_usd", "created_at")


def payload(row):
    """docs/10, implemented here from the text."""
    out = {k: row[k] for k in FIELDS}
    out["id"], out["case_id"] = str(out["id"]), str(out["case_id"])
    out["created_at"] = out["created_at"].astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    if out["token_cost_usd"] is not None:
        out["token_cost_usd"] = f"{out['token_cost_usd']:.6f}"
    return json.dumps(out, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def main(dsn):
    with psycopg.connect(dsn, row_factory=dict_row, options="-c default_transaction_read_only=on") as db:
        q = lambda sql: db.execute(sql).fetchall()
        one = lambda sql: next(iter(q(sql)[0].values()))

        entries = {}
        for row in q("select * from ledger_entries order by case_id, sequence_number"):
            entries.setdefault(row["case_id"], []).append(row)
        heads = {r["case_id"]: r for r in q("select * from case_chain_heads")}
        bad = []
        for case_id, rows in entries.items():
            previous = "0" * 64
            for position, row in enumerate(rows, 1):
                expected = hashlib.sha256(f"{previous}:{payload(row)}".encode()).hexdigest()
                if row["sequence_number"] != position or row["previous_hash"] != previous or row["entry_hash"] != expected:
                    bad.append((str(case_id)[:8], position))
                    break
                previous = row["entry_hash"]
            head = heads.get(case_id)
            if not head or head["sequence_number"] != len(rows) or head["head_hash"] != rows[-1]["entry_hash"]:
                bad.append((str(case_id)[:8], "head"))

        refs, unresolved = 0, []
        for case in q("select id, investigation from cases"):
            known = {e["evidence_id"] for e in case["investigation"].get("evidence", [])}
            for row in entries.get(case["id"], []):
                for ref in row["evidence_refs"]:
                    refs += 1
                    if ref not in known:
                        unresolved.append((str(case["id"])[:8], ref))
            cited = case["investigation"].get("investigator", {}).get("cited_evidence_ids", [])
            unresolved += [(str(case["id"])[:8], "cited " + c) for c in cited if c not in known]

        report = {
            "cases_by_status": {r["status"]: r["n"] for r in q("select status, count(*) n from cases group by 1 order by 1")},
            "alerts": one("select count(*) from alerts"),
            "alerts_without_raw_or_normalized": one("select count(*) from alerts where raw_payload is null or normalized is null"),
            "cases_with_indicators": one("select count(*) from cases where jsonb_array_length(indicators) > 0"),
            "ledger_entries": sum(map(len, entries.values())),
            "chains": len(entries),
            "chains_failing_independent_recomputation": bad,
            "cases_without_a_chain": one("select count(*) from cases c where not exists (select 1 from ledger_entries l where l.case_id=c.id)"),
            "evidence_refs_checked": refs,
            "evidence_refs_unresolved": unresolved,
            "agent_runs": {f"{r['node']}/{r['status']}": r["n"] for r in q("select node, status, count(*) n from agent_execution_runs group by 1,2 order by 1,2")},
            "approvals": {f"{r['state']}/{r['decision']}": r["n"] for r in q("select state, decision, count(*) n from approval_requests group by 1,2 order by 1,2")},
            "waiting_cases_without_pending_approval": one("""select count(*) from cases c where status in ('AWAITING_APPROVAL','ESCALATED')
                and not exists (select 1 from approval_requests a where a.case_id=c.id and a.state='PENDING')"""),
            "closed_without_policy_or_human_entry": one("""select count(*) from cases c where status='CLOSED_BENIGN'
                and not exists (select 1 from ledger_entries l where l.case_id=c.id and (l.action_type='approval.override_benign'
                    or (l.action_type='policy.decided' and l.output_json->>'auto_close'='true')))"""),
            "analyst_feedback": one("select count(*) from analyst_feedback"),
            "provider_requests": {f"{r['provider']}/{r['outcome']}": r["n"] for r in q("select provider, outcome, count(*) n from provider_request_logs group by 1,2 order by 1,2")},
            "quota_day_count_mismatches": q("""select s.provider, s.day_count, count(l.id) logged from api_quota_state s
                left join provider_request_logs l on l.provider=s.provider and (l.reserved_at at time zone 'utc')::date=s.day
                group by 1,2 having s.day_count <> count(l.id)"""),
            "cache_rows": one("select count(*) from ioc_cache"),
            "cache_rows_with_expiry_not_after_fetch": one("select count(*) from ioc_cache where expires_at <= fetched_at"),
            "cache_ttls": [f"{r['provider']}:{r['ttl']}" for r in q("select distinct provider, (expires_at - fetched_at)::text ttl from ioc_cache order by 1,2")],
            "checkpoint_threads": one("select count(distinct thread_id) from checkpoints"),
            "investigated_cases_without_checkpoint": one("""select count(*) from cases c where attempts > 0
                and not exists (select 1 from checkpoints k where k.thread_id = c.id::text)"""),
        }
    for key, value in report.items():
        print(f"{key}: {json.dumps(value, default=str)}")


main(sys.argv[1])
