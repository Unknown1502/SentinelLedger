"""Provider contract. Base URLs are constants and redirects are never followed (SEC-008)."""
import json
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone
from urllib.parse import quote

import httpx

from app.ledger.hash_chain import digest

MAX_BODY = 2_000_000


@dataclass
class ProviderResult:
    verdict: str  # malicious | suspicious | clean | not_listed | unknown | info
    observation: str
    digest: str
    confidence: int | None = None
    source_timestamp: str | None = None


class ProviderError(Exception):
    def __init__(self, kind: str, *, status: int | None = None, retry_after: float | None = None):
        super().__init__(kind)
        self.kind, self.status, self.retry_after = kind, status, retry_after


def retry_after_seconds(value: str | None) -> float | None:
    if not value:
        return None
    if value.isdigit():
        return float(value)
    try:
        return max(0.0, (parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds())
    except (TypeError, ValueError):
        return None


def seg(value: str) -> str:
    return quote(value, safe="")


class Provider:
    name = ""
    quota_key = ""
    types: tuple[str, ...] = ()
    simulated = False
    max_body = MAX_BODY

    def __init__(self, client: httpx.AsyncClient, key: str = ""):
        self.client, self.key = client, key

    @property
    def configured(self) -> bool:
        return bool(self.key)

    def supports(self, ioc_type: str) -> bool:
        return ioc_type in self.types

    def request(self, ioc_type: str, value: str) -> tuple[str, dict, dict]:
        raise NotImplementedError

    def parse(self, ioc_type: str, value: str, body: dict) -> ProviderResult:
        raise NotImplementedError

    def not_found(self, ioc_type: str, value: str) -> ProviderResult | None:
        """Override when HTTP 404 is a meaningful answer."""
        return None

    async def get_json(self, url: str, headers: dict, params: dict) -> tuple[int, dict | None]:
        try:
            async with self.client.stream("GET", url, headers=headers, params=params, follow_redirects=False) as resp:
                status = resp.status_code
                if status == 429:
                    raise ProviderError("rate_limited", status=status,
                                        retry_after=retry_after_seconds(resp.headers.get("Retry-After")))
                if status in (401, 403):
                    raise ProviderError("auth", status=status)
                if status >= 500:
                    raise ProviderError("server", status=status)
                if status == 404:
                    return status, None
                if status != 200:
                    raise ProviderError("bad_response", status=status)
                chunks, size = [], 0
                async for chunk in resp.aiter_bytes():
                    size += len(chunk)
                    if size > self.max_body:
                        raise ProviderError("bad_response", status=status)
                    chunks.append(chunk)
        except httpx.TimeoutException:
            raise ProviderError("timeout") from None
        except httpx.HTTPError:
            raise ProviderError("server") from None
        try:
            body = json.loads(b"".join(chunks))
        except ValueError:
            raise ProviderError("bad_response", status=status) from None
        if not isinstance(body, dict):
            raise ProviderError("bad_response", status=status)
        return status, body

    async def fetch(self, ioc_type: str, value: str) -> ProviderResult:
        url, headers, params = self.request(ioc_type, value)
        status, body = await self.get_json(url, headers, params)
        if body is None:
            result = self.not_found(ioc_type, value)
            if result is None:
                raise ProviderError("bad_response", status=status)
            return result
        try:
            return self.parse(ioc_type, value, body)
        except (KeyError, TypeError, ValueError, IndexError, AttributeError):
            raise ProviderError("bad_response", status=status) from None

    def result(self, verdict: str, observation: str, raw, **kw) -> ProviderResult:
        return ProviderResult(verdict=verdict, observation=observation[:500], digest=digest(_no_floats(raw)), **kw)


def _no_floats(value):
    if isinstance(value, float):
        return repr(value)
    if isinstance(value, dict):
        return {k: _no_floats(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_no_floats(v) for v in value]
    return value
