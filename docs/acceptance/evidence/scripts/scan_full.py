import json, sys, time
from common import A, call, sql
ids = [str(r[0]) for r in sql(sys.argv[1], "select id from cases order by created_at")]
flagged = {}
for cid in ids:
    status, v, _ = call("GET", f"/api/v1/cases/{cid}/verify-chain")
    assert status == 200, (cid, status, v)
    if not v["records_match"]:
        flagged[cid] = {"chain_valid": v["valid"], "mismatches": v["mismatches"]}
    time.sleep(0.27)
known = {(A / "logs" / f).read_text().strip() for f in ["tamper_case.txt", "tamper_side.txt", "retest_original.txt", "retest_verdict.txt", "retest_investigation.txt", "retest_status.txt"]}
known |= {"79bb1965-70ec-4057-997d-82ddb7e62c63", "4cca9405-3382-427e-8e50-f8fd9fa73963"}  # truncation and gap targets
print(json.dumps({"database": sys.argv[1], "cases": len(ids), "flagged": flagged, "flagged_equals_tampered": set(flagged) == known}, indent=1))
