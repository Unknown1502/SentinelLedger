"""Canonical serialisation and hash-chain verification (docs/10)."""
import hashlib
import json
import math
import unicodedata
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

GENESIS = "0" * 64
ENTRY_FIELDS = (
    "id", "case_id", "sequence_number", "agent_name", "action_type", "input_digest",
    "output_json", "evidence_refs", "latency_ms", "token_cost_usd", "created_at",
)


def clean_text(value: str) -> str:
    """NFC text without U+0000 or unpaired surrogates (PostgreSQL JSONB rejects both)."""
    value = value.encode("utf-8", "ignore").decode("utf-8")
    return unicodedata.normalize("NFC", value.replace("\x00", ""))


def format_ts(value: datetime) -> str:
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def normalize(value: Any) -> Any:
    """Make a value survive a JSONB round trip unchanged."""
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("non-finite number")
        return f"{value:.6f}"
    if isinstance(value, Decimal):
        return f"{value:.6f}"
    if isinstance(value, str):
        return clean_text(value)
    if isinstance(value, datetime):
        return format_ts(value)
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, dict):
        return {clean_text(str(k)): normalize(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [normalize(v) for v in value]
    raise TypeError(f"unsupported type in ledger payload: {type(value).__name__}")


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def digest(value: Any) -> str:
    return hashlib.sha256(canonical_json(normalize(value)).encode("utf-8")).hexdigest()


def compute_hash(previous_hash: str, payload: dict) -> str:
    return hashlib.sha256(f"{previous_hash}:{canonical_json(payload)}".encode("utf-8")).hexdigest()


def verify_entries(entries: list[dict], head_sequence: int, head_hash: str) -> dict:
    """Recompute the chain from genesis. `entries` must be ordered by sequence number."""

    def result(valid, broken=None, expected=None, actual=None, verified=0):
        return {
            "valid": valid, "broken_at_sequence": broken, "expected_hash": expected,
            "actual_hash": actual, "verified_entries": verified, "chain_head": head_hash,
        }

    previous = GENESIS
    for position, entry in enumerate(entries, start=1):
        if entry["sequence_number"] != position:
            return result(False, position, previous, entry["entry_hash"], position - 1)
        if entry["previous_hash"] != previous:
            return result(False, position, previous, entry["previous_hash"], position - 1)
        expected = compute_hash(previous, {k: entry[k] for k in ENTRY_FIELDS})
        if expected != entry["entry_hash"]:
            return result(False, position, expected, entry["entry_hash"], position - 1)
        previous = expected
    if head_sequence != len(entries) or head_hash != previous:
        return result(False, len(entries) + 1, head_hash, previous, len(entries))
    return result(True, verified=len(entries))
