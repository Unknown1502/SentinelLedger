"""Bounds on untrusted JSON (SEC-004)."""
from typing import Any

from app.ledger.hash_chain import clean_text

MAX_DEPTH, MAX_ITEMS, MAX_STRING = 8, 2000, 8192


class PayloadError(ValueError):
    pass


def printable(text: str) -> str:
    """Drop what PostgreSQL or a log viewer cannot hold: NULs, lone surrogates and control characters."""
    return "".join(c for c in clean_text(text) if c >= " " or c in "\n\t\r")


def bounded(value: Any) -> Any:
    """Return a cleaned copy, or raise PayloadError when a limit is exceeded."""
    budget = [MAX_ITEMS]

    def walk(node, depth):
        budget[0] -= 1
        if budget[0] < 0:
            raise PayloadError("payload has too many elements")
        if depth > MAX_DEPTH:
            raise PayloadError("payload is nested too deeply")
        if isinstance(node, str):
            if len(node) > MAX_STRING:
                raise PayloadError(f"a string exceeds {MAX_STRING} characters")
            return printable(node)
        if isinstance(node, dict):
            return {walk(str(k), depth + 1): walk(v, depth + 1) for k, v in node.items()}
        if isinstance(node, list):
            return [walk(v, depth + 1) for v in node]
        if isinstance(node, float) and (node != node or node in (float("inf"), float("-inf"))):
            raise PayloadError("non-finite number")
        return node

    return walk(value, 0)
