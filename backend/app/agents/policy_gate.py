"""Deterministic closure policy (FR-014). Pure function: no I/O, no model, no configuration lookups."""

SAFE_SEVERITIES = {"low", "medium"}
NEVER_AUTO_CLOSE_FAMILIES = {"malware", "exploit_attempt"}


def evaluate(state: dict, *, min_confidence: float) -> dict:
    investigator = state.get("investigator") or {}
    skeptic = state.get("skeptic") or {}
    evidence = state.get("evidence") or []
    hostile = sorted({e["verdict"] for e in evidence if e["verdict"] in ("malicious", "suspicious")})
    unknown_hash = any(e["verdict"] == "unknown" and e["indicator_type"] in ("md5", "sha1", "sha256") for e in evidence)
    gaps = state.get("telemetry_gaps") or []

    checks = [
        ("PG-01", investigator.get("verdict") == "benign", "investigator verdict is benign"),
        ("PG-02", skeptic.get("verdict") == "concur", "skeptic concurs"),
        ("PG-03", float(investigator.get("confidence") or 0) >= min_confidence, f"confidence >= {min_confidence}"),
        ("PG-04", not state.get("detector_injection") and not skeptic.get("injection_detected"), "no prompt injection detected"),
        ("PG-05", not state.get("critical_degraded"), "no critical evidence source degraded"),
        ("PG-06", not hostile, "no malicious or suspicious evidence"),
        ("PG-07", not unknown_hash, "no unknown file hash"),
        ("PG-08", state.get("severity") in SAFE_SEVERITIES, "severity is low or medium"),
        ("PG-09", state.get("family") not in NEVER_AUTO_CLOSE_FAMILIES, "family may be auto-closed"),
        ("PG-10", investigator.get("valid") is True and skeptic.get("valid") is True, "both model outputs are valid"),
        ("PG-11", not gaps, "required telemetry present" + (f" (missing: {', '.join(gaps)})" if gaps else "")),
        ("PG-12", not state.get("prior_escalation"), "no prior human escalation"),
    ]
    return {
        "auto_close": all(passed for _, passed, _ in checks),
        "checks": [{"id": i, "passed": bool(p), "description": d} for i, p, d in checks],
    }
