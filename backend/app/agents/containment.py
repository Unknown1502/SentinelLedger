"""Dry-run containment drafts (FR-016). Descriptions only: nothing here is executable or executed."""
import re

_SAFE_USER = re.compile(r"^[A-Za-z0-9._@\\-]{1,64}$")


def draft(bundle: dict, pack: dict, investigation: dict) -> list[dict]:
    hostile = {r["indicator"] for r in pack["records"]
               if r["indicator_type"] == "ip" and r["verdict"] in ("malicious", "suspicious")}
    actions = [{
        "action": "block_ip", "target": ip,
        "description": f"Add a deny rule for {ip} on the perimeter firewall.",
        "rollback": f"Remove the deny rule for {ip}.",
    } for ip in sorted(hostile)]
    user = bundle.get("user")
    if user and investigation["verdict"] != "benign" and _SAFE_USER.match(user):
        actions.append({
            "action": "review_account", "target": user,
            "description": f"Review recent activity for account {user}; lock it if the activity is not theirs.",
            "rollback": f"Unlock account {user} and re-issue its credentials.",
        })
    return [{**a, "executed": False, "mode": "dry_run"} for a in actions]
