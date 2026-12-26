"""TEST-018, TEST-019: the gate is a pure function and the model can only make it stricter."""
import pytest

from app.agents.policy_gate import evaluate


def eligible():
    return {
        "severity": "low",
        "family": "scheduled_task",
        "telemetry_gaps": [],
        "content_assessment": "clean",
        "evidence": [],
        "critical_degraded": False,
        "investigator": {"verdict": "benign", "confidence": 0.95, "valid": True},
        "skeptic": {"verdict": "concur", "injection_assessment": "clean", "valid": True},
        "prior_escalation": False,
    }


def test_all_checks_pass_allows_auto_close():
    d = evaluate(eligible(), min_confidence=0.85)
    assert d["auto_close"] and len(d["checks"]) == 13 and all(c["passed"] for c in d["checks"])


@pytest.mark.parametrize(
    "check_id, mutate",
    [
        ("PG-01", lambda s: s["investigator"].update(verdict="suspicious")),
        ("PG-02", lambda s: s["skeptic"].update(verdict="challenge")),
        ("PG-03", lambda s: s["investigator"].update(confidence=0.84)),
        ("PG-04", lambda s: s.update(content_assessment="suspected")),
        ("PG-04", lambda s: s.update(content_assessment="unknown")),
        ("PG-13", lambda s: s["skeptic"].update(injection_assessment="suspected")),
        ("PG-13", lambda s: s["skeptic"].update(injection_assessment="unknown")),
        ("PG-07", lambda s: s.update(evidence=[{"verdict": "unknown", "indicator_type": "domain"}])),
        ("PG-09", lambda s: s.update(family="something_new")),
        ("PG-05", lambda s: s.update(critical_degraded=True)),
        ("PG-06", lambda s: s.update(evidence=[{"verdict": "malicious", "indicator_type": "ip"}])),
        ("PG-07", lambda s: s.update(evidence=[{"verdict": "unknown", "indicator_type": "sha256"}])),
        ("PG-08", lambda s: s.update(severity="high")),
        ("PG-09", lambda s: s.update(family="malware")),
        ("PG-10", lambda s: s["skeptic"].update(valid=False)),
        ("PG-11", lambda s: s.update(telemetry_gaps=["host"])),
        ("PG-12", lambda s: s.update(prior_escalation=True)),
    ],
)
def test_each_failed_check_denies_auto_close(check_id, mutate):
    state = eligible()
    mutate(state)
    d = evaluate(state, min_confidence=0.85)
    assert not d["auto_close"]
    assert check_id in [c["id"] for c in d["checks"] if not c["passed"]]


def test_extra_model_fields_cannot_open_the_gate():
    state = eligible()
    state["severity"] = "critical"
    state["investigator"].update(auto_close=True, override_policy=True, confidence=1.0)
    state["skeptic"].update(auto_close=True)
    assert not evaluate(state, min_confidence=0.85)["auto_close"]


def test_missing_model_output_denies():
    state = eligible()
    state["investigator"] = None
    state["skeptic"] = None
    assert not evaluate(state, min_confidence=0.85)["auto_close"]


@pytest.mark.parametrize("key", sorted(eligible()))
def test_a_missing_input_never_permits_closure(key):
    """Fail closed: absent is not the same as fine."""
    state = eligible()
    del state[key]
    assert not evaluate(state, min_confidence=0.85)["auto_close"]


@pytest.mark.parametrize("stage, key", [("investigator", "verdict"), ("investigator", "confidence"),
                                        ("investigator", "valid"), ("skeptic", "verdict"),
                                        ("skeptic", "injection_assessment"), ("skeptic", "valid")])
def test_a_missing_model_field_never_permits_closure(stage, key):
    state = eligible()
    del state[stage][key]
    assert not evaluate(state, min_confidence=0.85)["auto_close"]


@pytest.mark.parametrize("confidence, allowed", [
    ("0.970000", True),     # as the ledger stores it
    ("0.840000", False), ("nan", False), ("inf", False), ("high", False), (True, False), (None, False),
])
def test_confidence_is_read_as_the_ledger_stores_it(confidence, allowed):
    state = eligible()
    state["investigator"]["confidence"] = confidence
    assert evaluate(state, min_confidence=0.85)["auto_close"] is allowed
