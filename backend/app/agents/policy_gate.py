"""Deterministic closure policy (FR-014). Pure function: no I/O, no model, no configuration lookups.

Every check asks for proof. An input that is missing, empty of meaning or of the wrong type fails it (ADR-006).
"""
import math

POLICY_VERSION = 2  # recorded with each decision; replay only re-judges decisions of the same version
SAFE_SEVERITIES = {"low", "medium"}
CLOSABLE_FAMILIES = {"authentication", "network", "scheduled_task", "backup", "other"}


def _number(value) -> float:
    """The ledger stores fractions as strings. Anything unreadable or not finite scores zero."""
    if isinstance(value, bool):
        return 0.0
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0
    return number if math.isfinite(number) else 0.0


def evaluate(state: dict, *, min_confidence: float) -> dict:
    investigator = state.get("investigator") or {}
    skeptic = state.get("skeptic") or {}
    evidence = state.get("evidence")
    assessed = isinstance(evidence, list)
    verdicts = {e.get("verdict") for e in evidence} if assessed else set()
    confidence = _number(investigator.get("confidence"))
    gaps = state.get("telemetry_gaps")

    checks = [
        ("PG-01", investigator.get("verdict") == "benign", "investigator verdict is benign"),
        ("PG-02", skeptic.get("verdict") == "concur", "skeptic concurs"),
        ("PG-03", confidence >= min_confidence, f"confidence >= {min_confidence}"),
        ("PG-04", state.get("content_assessment") == "clean", "alert content verified against an approved profile"),
        ("PG-05", state.get("critical_degraded") is False, "no critical evidence source degraded"),
        ("PG-06", assessed and not verdicts & {"malicious", "suspicious"}, "no malicious or suspicious evidence"),
        ("PG-07", assessed and "unknown" not in verdicts, "every indicator has a known reputation"),
        ("PG-08", state.get("severity") in SAFE_SEVERITIES, "severity is low or medium"),
        ("PG-09", state.get("family") in CLOSABLE_FAMILIES, "family may be auto-closed"),
        ("PG-10", investigator.get("valid") is True and skeptic.get("valid") is True, "both model outputs are valid"),
        ("PG-11", gaps == [], "required telemetry present" + (f" (missing: {', '.join(gaps)})" if gaps else "")),
        ("PG-12", state.get("prior_escalation") is False, "no prior human escalation"),
        ("PG-13", skeptic.get("injection_assessment") == "clean", "reviewer assessed the alert as free of manipulation"),
    ]
    return {
        "auto_close": all(passed for _, passed, _ in checks),
        "checks": [{"id": i, "passed": bool(p), "description": d} for i, p, d in checks],
    }
