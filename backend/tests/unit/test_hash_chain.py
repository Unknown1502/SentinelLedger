import copy
import hashlib

from app.ledger import hash_chain as hc


def make_entry(seq, previous, output):
    payload = {
        "id": f"00000000-0000-0000-0000-{seq:012d}",
        "case_id": "c",
        "sequence_number": seq,
        "agent_name": "triage",
        "action_type": "completed",
        "input_digest": "d",
        "output_json": hc.normalize(output),
        "evidence_refs": [],
        "latency_ms": 1,
        "token_cost_usd": None,
        "created_at": "2026-12-27T00:00:00.000000Z",
    }
    return {**payload, "previous_hash": previous, "entry_hash": hc.compute_hash(previous, payload)}


def chain(n=3):
    out, prev = [], hc.GENESIS
    for i in range(1, n + 1):
        e = make_entry(i, prev, {"i": i})
        out.append(e)
        prev = e["entry_hash"]
    return out


def test_hash_formula_is_sha256_of_previous_colon_canonical_json():
    expected = hashlib.sha256(("0" * 64 + ':{"a":1,"b":null}').encode()).hexdigest()
    assert hc.compute_hash(hc.GENESIS, {"b": None, "a": 1}) == expected


def test_canonical_json_is_stable_for_unicode_floats_and_nul():
    a = hc.canonical_json(hc.normalize({"z": "e\u0301\x00", "f": 0.1 + 0.2}))
    assert a == '{"f":"0.300000","z":"\u00e9"}'


def test_non_finite_numbers_are_rejected():
    import pytest

    with pytest.raises(ValueError):
        hc.normalize({"x": float("nan")})


def test_intact_chain_verifies():
    c = chain()
    r = hc.verify_entries(c, 3, c[-1]["entry_hash"])
    assert r["valid"] and r["verified_entries"] == 3 and r["broken_at_sequence"] is None


def test_edited_entry_is_detected():
    c = chain()
    bad = copy.deepcopy(c)
    bad[1]["output_json"] = {"i": 99}
    r = hc.verify_entries(bad, 3, c[-1]["entry_hash"])
    assert not r["valid"] and r["broken_at_sequence"] == 2 and r["expected_hash"] != r["actual_hash"]


def test_removed_duplicated_and_truncated_entries_are_detected():
    c = chain()
    head = c[-1]["entry_hash"]
    assert hc.verify_entries([c[0], c[2]], 3, head)["broken_at_sequence"] == 2
    assert hc.verify_entries([c[0], c[1], c[1], c[2]], 3, head)["broken_at_sequence"] == 3
    truncated = hc.verify_entries(c[:2], 3, head)
    assert not truncated["valid"] and truncated["broken_at_sequence"] == 3
    assert not hc.verify_entries([], 3, head)["valid"]
