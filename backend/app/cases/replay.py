"""Historical replay (FR-017): stored records only. No broker and no model is reachable from here."""
from app.agents.policy_gate import POLICY_VERSION, evaluate
from app.api.errors import ApiError
from app.cases import consistency
from app.ledger import service as ledger


async def replay(session, case_id) -> dict:
    verification = await consistency.check(session, case_id)
    if not verification["valid"]:
        raise ApiError(409, f"ledger verification failed at sequence {verification['broken_at_sequence']}; "
                            "replay of an altered record is refused")
    entries = await ledger.load_entries(session, case_id)
    recheck = None
    decided = next((e for e in reversed(entries) if e["action_type"] == "policy.decided"), None)
    if decided:
        out = decided["output_json"]
        version = out.get("policy_version", 1)
        again = None
        if version == POLICY_VERSION:  # other rules cannot confirm or contradict a past decision
            again = evaluate(out["inputs"], min_confidence=float(out["min_confidence"]))["auto_close"]
        recheck = {"recorded_auto_close": out["auto_close"], "recomputed_auto_close": again,
                   "matches": None if again is None else out["auto_close"] == again,
                   "recorded_policy_version": version}
    return {
        "mode": "historical_replay", "case_id": str(case_id), "verification": verification,
        "policy_recheck": recheck, "fetched_new_intelligence": False, "called_model": False, "timeline": entries,
    }
