"""Is this alert's content verifiably routine? (ADR-006)

`clean` is earned, never assumed: an operator must have approved the rule's shape, and every field of the raw
payload must match it. The pattern detector can only make the answer worse.
"""
import ipaddress
import json
import logging
import re
from pathlib import Path

from app.security.injection import detect_injection

CLEAN, SUSPECTED, UNKNOWN = "clean", "suspected", "unknown"
ROOT = Path(__file__).resolve().parents[3]  # the repository, or /srv in the container
MAX_REASONS, MAX_PATH = 10, 80

# Delivery metadata every source sends. Neither is shown to a model.
ENVELOPE = {
    "timestamp": {"pattern": r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,9})?(Z|[+-]\d{2}:?\d{2})?"},
    "id": {"pattern": r"[A-Za-z0-9._:-]{1,64}"},
    "event_id": {"pattern": r"[A-Za-z0-9._:-]{1,64}"},
}
log = logging.getLogger("sentinel.content")


def _is_ip(value) -> bool:
    if not isinstance(value, str) or "%" in value:  # an IPv6 zone id can hold any text
        return False
    try:
        ipaddress.ip_address(value)
    except ValueError:
        return False
    return True


_NAMED = {
    "integer": lambda v: type(v) is int,
    "boolean": lambda v: type(v) is bool,
    "ip": _is_ip,
    "empty": lambda v: v == {} or v == [],
}


def _matcher(spec):
    if isinstance(spec, str) and spec in _NAMED:
        return _NAMED[spec]
    if isinstance(spec, dict) and len(spec) == 1:
        allowed, pattern = spec.get("one_of"), spec.get("pattern")
        if isinstance(allowed, list) and allowed and all(isinstance(a, (str, int)) for a in allowed):
            return lambda v: any(type(v) is type(a) and v == a for a in allowed)
        if isinstance(pattern, str):
            compiled = re.compile(pattern)
            return lambda v: isinstance(v, str) and compiled.fullmatch(v) is not None
    raise ValueError(f"unknown field specification: {spec!r}")


def _leaves(node, path=""):
    """(path, value) for every leaf. A path of None marks a key that could be mistaken for a path."""
    if isinstance(node, dict) and node:
        for key, value in node.items():
            if any(c in key for c in ".[]"):
                yield None, key
            else:
                yield from _leaves(value, f"{path}.{key}" if path else key)
    elif isinstance(node, list) and node:
        for value in node:
            yield from _leaves(value, f"{path}[]")
    else:
        yield path, node


def _result(assessment: str, reasons: list[str]) -> dict:
    return {"assessment": assessment, "reasons": reasons[:MAX_REASONS]}


class Profiles:
    def __init__(self, rules: dict):
        self._rules = rules

    def __len__(self) -> int:
        return len(self._rules)

    @classmethod
    def load(cls, path: str | Path = "") -> "Profiles":
        """No path means no approvals. A file that cannot be read or understood stops startup."""
        if not str(path):
            return cls({})
        file = Path(path)
        if not file.is_absolute():
            file = ROOT / file
        rules = {}
        try:
            for entry in json.loads(file.read_text(encoding="utf-8"))["profiles"]:
                key = (entry["source"], entry["rule_id"])
                if key in rules:
                    raise ValueError(f"two profiles for {key}")
                if not all(isinstance(part, str) and part for part in key) or not entry["fields"]:
                    raise ValueError(f"profile {key} needs a source, a rule_id and fields")
                rules[key] = {name: _matcher(spec) for name, spec in {**ENVELOPE, **entry["fields"]}.items()}
        except (OSError, KeyError, TypeError, AttributeError, ValueError, re.error) as exc:
            raise ValueError(f"cannot use auto-close profiles {file}: {exc}") from exc
        return cls(rules)

    def assess(self, source: str, rule_id: str | None, raw) -> dict:
        try:
            if detect_injection(raw)["detected"]:
                return _result(SUSPECTED, ["the injection detector matched"])
            rules = self._rules.get((source, rule_id))
            if rules is None:
                return _result(UNKNOWN, ["no approved profile for this rule"])
            reasons = []
            for path, value in _leaves(raw):
                if path is None:
                    reasons.append("a field name contains '.', '[' or ']'")
                elif path not in rules:
                    reasons.append(f"field not in the approved profile: {path[:MAX_PATH]}")
                elif not rules[path](value):
                    reasons.append(f"value outside the approved profile: {path[:MAX_PATH]}")
            return _result(UNKNOWN if reasons else CLEAN, reasons)
        except Exception as exc:  # any failure to assess is "unknown", and is logged without the payload
            log.error("content_assessment_failed", extra={"error": type(exc).__name__})
            return _result(UNKNOWN, ["the assessment failed"])
