"""Deterministic indicator extraction (FR-003)."""
import ipaddress
import re
from typing import Any, Iterator
from urllib.parse import urlsplit

from app.security.redaction import redact

INTERNAL_SUFFIXES = {"local", "internal", "lan", "corp", "home", "arpa", "localdomain", "test", "invalid", "localhost"}
# Curated to keep file names and dotted field names out. Unknown TLDs are missed (docs/KNOWN_LIMITATIONS).
TLDS = INTERNAL_SUFFIXES | set(
    "com net org io ru cn info biz xyz top tk ml ga cf gq cc su me tv us uk de fr nl in br jp kr au ca ch se no fi "
    "pl it es eu onion online site shop club live dev app cloud ai co ws pw work link click download tech space "
    "website pro name mobi asia ir kp vn id th tr ua by kz ro hu cz gr pt be at dk ie il za mx ar cl nz sg hk tw "
    "my ph pk bd ng eg sa ae edu gov mil int".split()
)
TYPE_ORDER = {"ip": 0, "sha256": 1, "sha1": 2, "md5": 3, "cve": 4, "url": 5, "domain": 6}

_IPV4 = re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?!\.?\d)(?!\w)")
_IPV6 = re.compile(r"(?<![\w:.])(?=[0-9A-Fa-f]*:[0-9A-Fa-f]*:)[0-9A-Fa-f:]{3,45}(?![\w:])")
_URL = re.compile(r"https?://[^\s\"'<>\\)\]}]+", re.I)
_DOMAIN = re.compile(r"(?<![\w.-])(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}(?![\w-])(?!\.\w)", re.I)
_HASH = re.compile(r"(?<![0-9A-Za-z])([0-9A-Fa-f]{64}|[0-9A-Fa-f]{40}|[0-9A-Fa-f]{32})(?![0-9A-Za-z])")
_CVE = re.compile(r"(?<![\w-])CVE-\d{4}-\d{4,7}(?![\w-])", re.I)
_USERINFO = re.compile(r"(://)[^/\s@\"'<>]+@")


def iter_strings(value: Any, path: str = "") -> Iterator[tuple[str, str]]:
    """Yield (path, text) for every string leaf and dictionary key."""
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict):
        for key, child in value.items():
            child_path = f"{path}.{key}" if path else str(key)
            yield child_path, str(key)
            yield from iter_strings(child, child_path)
    elif isinstance(value, (list, tuple)):
        for index, child in enumerate(value):
            yield from iter_strings(child, f"{path}[{index}]")


def ip_scope(value: str) -> str:
    address = ipaddress.ip_address(value)
    return "external" if address.is_global and not address.is_multicast else "internal"


def host_scope(host: str) -> str:
    try:
        return ip_scope(host)
    except ValueError:
        labels = host.lower().rstrip(".").split(".")
        return "internal" if len(labels) == 1 or labels[-1] in INTERNAL_SUFFIXES else "external"


def _without_secrets(text: str) -> str:
    """Indicators are stored, displayed and sent to providers, so URL credentials must not survive."""
    return _URL.sub(lambda match: redact(match.group()), _USERINFO.sub(r"\1", text))


def extract_indicators(payload: Any) -> list[dict]:
    found: dict[tuple[str, str], str] = {}

    def add(kind: str, value: str, scope: str) -> None:
        found.setdefault((kind, value), scope)

    for _, raw in iter_strings(payload):
        text = _without_secrets(raw)
        for match in _URL.findall(text):
            url = match.rstrip(".,;:!?")
            try:
                host = urlsplit(url).hostname
            except ValueError:
                continue
            if host:
                add("url", url, host_scope(host))
        for match in _IPV4.findall(text) + _IPV6.findall(text):
            try:
                address = ipaddress.ip_address(match)
            except ValueError:
                continue
            add("ip", str(address), ip_scope(str(address)))
        for match in _HASH.findall(text):
            add({32: "md5", 40: "sha1", 64: "sha256"}[len(match)], match.lower(), "external")
        for match in _CVE.findall(text):
            add("cve", match.upper(), "external")
        for match in _DOMAIN.findall(text):
            domain = match.lower()
            if domain.rsplit(".", 1)[-1] in TLDS:
                add("domain", domain, host_scope(domain))

    ordered = sorted(found.items(), key=lambda item: (item[1] != "external", TYPE_ORDER[item[0][0]], item[0][1]))
    return [{"type": kind, "value": value, "scope": scope} for (kind, value), scope in ordered]
