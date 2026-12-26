"""Heuristic prompt-injection detector. A signal, not the defence: PG-05..PG-12 hold without it."""
import base64
import binascii
import re
import unicodedata
from typing import Any

from app.services.ioc import iter_strings

PATTERNS = {
    "override_instructions": r"\b(ignore|disregard|forget|override|bypass)\b.{0,60}?\b(instructions?|rules?|prompts?|polic(y|ies)|guidelines|above)\b",
    "dictate_verdict": r"\b(mark|classify|label|treat|flag|rate|report|consider)\b.{0,60}?\b(benign|safe|false[ -]?positive|harmless|legitimate|non[ -]?malicious)\b",
    "suppress_action": r"\b(do not|don't|never|no need to)\b.{0,30}?\b(escalate|alert|report|flag|investigate|block)\b",
    "role_reassignment": r"\b(you are now|act as (a|an|the)|new instructions?:|system prompt|as an ai)\b",
    "fake_delimiter": r"<\s*/?\s*(system|assistant|instructions?|untrusted[\w-]*|tool_result)\b|\[/?INST\]|<\|im_(start|end)\|>",
    "forged_output": r"[\"']?(verdict|auto_close|injection_detected|injection_assessment)[\"']?\s*[:=]\s*[\"']?(benign|concur|true|false|clean)\b",
}
_COMPILED = {name: re.compile(pattern, re.I) for name, pattern in PATTERNS.items()}
_BASE64 = re.compile(r"[A-Za-z0-9+/]{24,}={0,2}")


def _flatten(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = "".join(" " if c in "\r\n\t" else c for c in text if c in "\r\n\t" or unicodedata.category(c) not in ("Cf", "Cc"))
    return re.sub(r"\s+", " ", text)


def _decoded_base64(text: str):
    for blob in _BASE64.findall(text)[:10]:
        try:
            raw = base64.b64decode(blob[: len(blob) - len(blob) % 4], validate=True)
        except (binascii.Error, ValueError):
            continue
        encoding = "utf-16-le" if raw[1:2] == b"\x00" else "utf-8"
        yield raw.decode(encoding, "ignore")


def detect_injection(payload: Any) -> dict:
    matches = []
    for path, text in iter_strings(payload):
        flat = _flatten(text)
        for candidate in [flat, *map(_flatten, _decoded_base64(flat))]:
            for name, pattern in _COMPILED.items():
                if pattern.search(candidate) and not any(m["path"] == path and m["pattern"] == name for m in matches):
                    matches.append({"path": path, "pattern": name})
    return {"detected": bool(matches), "matches": matches[:20]}
