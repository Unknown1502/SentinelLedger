"""Remove secrets from alert content before it reaches a model (SEC-007)."""
import re
from typing import Any

MASK = "[REDACTED]"
_SECRET_KEY = re.compile(r"(pass(word|wd)?$|^pwd$|secret|token$|api[_-]?key|authorization|cookie|private[_-]?key|credential)", re.I)
_RULES = [
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(-----END [A-Z ]*PRIVATE KEY-----|$)", re.S), MASK),
    # Every rule must stay linear on hostile text: redaction runs on the event loop.
    (re.compile(r"(?<![\w-])eyJ[\w-]{5,}\.[\w-]{5,}\.[\w-]{5,}"), MASK),
    (re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b"), MASK),
    (re.compile(r"\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]{8,}", re.I), rf"\1 {MASK}"),
    (re.compile(r"(://)[^/\s:@]+:[^/\s@]+@"), rf"\1{MASK}@"),
    (re.compile(r"(--?(?:password|passwd|token|secret))([ =]+)\S+", re.I), rf"\1\2{MASK}"),
    (re.compile(r"\b(password|passwd|pwd|secret|client_secret|token|access_token|api[_-]?key|access_key)([\"']?\s*[=:]\s*[\"']?)[^\s\"'&;,]+", re.I), rf"\1\2{MASK}"),
]


def redact(value: Any) -> Any:
    if isinstance(value, str):
        for pattern, replacement in _RULES:
            value = pattern.sub(replacement, value)
        return value
    if isinstance(value, dict):
        return {k: MASK if _SECRET_KEY.search(str(k)) and v not in (None, "") else redact(v) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v) for v in value]
    return value
