"""Source-specific input adapters producing one normalised shape (FR-001, FR-004)."""
import re
from datetime import datetime, timedelta, timezone

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from app.security.limits import PayloadError

__all__ = ["PayloadError", "NormalizedAlert", "adapt"]


class NormalizedAlert(BaseModel):
    source: str
    event_id: str | None = None
    timestamp: datetime
    title: str = Field(min_length=1, max_length=300)
    severity: str
    family: str
    host: str | None = Field(default=None, max_length=255)
    user: str | None = Field(default=None, max_length=255)
    rule_id: str | None = Field(default=None, max_length=128)
    fields: dict


class _Strict(BaseModel):
    model_config = ConfigDict(extra="allow")

    timestamp: datetime

    @field_validator("timestamp", mode="before")
    @classmethod
    def rfc3339_only(cls, value):
        if not isinstance(value, str) or not re.match(r"^\d{4}-\d{2}-\d{2}T", value):
            raise ValueError("timestamp must be an RFC 3339 string")
        return re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", value)

    @field_validator("timestamp")
    @classmethod
    def plausible(cls, value):
        value = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
        if value.year < 2000 or value > datetime.now(timezone.utc) + timedelta(days=2):
            raise ValueError("timestamp is out of range")
        return value.astimezone(timezone.utc)


class _WazuhRule(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str | int
    level: int = Field(ge=0, le=16)
    description: str = Field(min_length=1)
    groups: list[str] = []


class _Wazuh(_Strict):
    rule: _WazuhRule
    id: str | None = None
    agent: dict = {}
    data: dict = {}


class _Sigma(_Strict):
    title: str = Field(min_length=1)
    level: str = Field(pattern="^(informational|low|medium|high|critical)$")
    id: str | None = None
    tags: list[str] = []
    fields: dict = {}


class _Generic(_Strict):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1)
    severity: str = Field(pattern="^(low|medium|high|critical)$")
    event_id: str | None = None
    host: str | None = None
    user: str | None = None
    rule_id: str | None = None
    fields: dict = {}


FAMILIES = [
    ("malware", r"malware|trojan|virus|ransomware|yara|rootkit|webshell"),
    ("exploit_attempt", r"exploit|cve-\d|injection|\brce\b|log4j|log4shell|shellshock|web[ _]attack|traversal"),
    ("authentication", r"ssh|log[io]n|authentication|brute|password|credential"),
    ("backup", r"backup"),
    ("scheduled_task", r"cron|scheduled[ _]task"),
    ("network", r"firewall|port[ _]?scan|connection|beacon|\bc2\b|dns"),
]


def classify(text: str) -> str:
    lowered = text.lower()
    return next((name for name, pattern in FAMILIES if re.search(pattern, lowered)), "other")


def _text(value) -> str | None:
    return str(value)[:255] if isinstance(value, (str, int)) and str(value).strip() else None


def _first(mapping: dict, *keys) -> str | None:
    lowered = {str(k).lower(): v for k, v in mapping.items()}
    return next((t for k in keys if (t := _text(lowered.get(k)))), None)


def _wazuh(alert: dict) -> dict:
    m = _Wazuh.model_validate(alert)
    level = m.rule.level
    severity = "low" if level <= 4 else "medium" if level <= 7 else "high" if level <= 11 else "critical"
    fields = {k: v for k, v in alert.items() if k not in ("timestamp", "id")}
    return dict(event_id=m.id, timestamp=m.timestamp, title=m.rule.description[:300], severity=severity,
                host=_first(m.agent, "name", "id"), user=_first(m.data, "dstuser", "srcuser", "user"),
                rule_id=str(m.rule.id), fields=fields, hint=" ".join(m.rule.groups))


def _sigma(alert: dict) -> dict:
    m = _Sigma.model_validate(alert)
    fields = {k: v for k, v in alert.items() if k not in ("timestamp", "id")}
    return dict(event_id=m.id, timestamp=m.timestamp, title=m.title[:300],
                severity="low" if m.level == "informational" else m.level,
                host=_first(m.fields, "computer", "host", "hostname"), user=_first(m.fields, "user", "username"),
                rule_id=m.id, fields=fields, hint=" ".join(m.tags))


def _generic(alert: dict) -> dict:
    m = _Generic.model_validate(alert)
    return dict(event_id=m.event_id, timestamp=m.timestamp, title=m.title[:300], severity=m.severity,
                host=_text(m.host), user=_text(m.user), rule_id=_text(m.rule_id), fields=m.fields, hint="")


ADAPTERS = {"wazuh": _wazuh, "sigma": _sigma, "generic": _generic}


def adapt(source: str, alert: dict) -> NormalizedAlert:
    if source not in ADAPTERS:
        raise PayloadError(f"unsupported source; expected one of {sorted(ADAPTERS)}")
    if not isinstance(alert, dict):
        raise PayloadError("alert must be a JSON object")
    try:
        data = ADAPTERS[source](alert)
        hint = data.pop("hint")
        family = classify(f"{data['title']} {hint}")
        return NormalizedAlert(source=source, family=family, **data)
    except ValidationError as exc:
        first = exc.errors(include_url=False, include_input=False)[0]
        where = ".".join(str(p) for p in first["loc"])
        raise PayloadError(f"invalid {source} alert: {where}: {first['msg']}") from None
