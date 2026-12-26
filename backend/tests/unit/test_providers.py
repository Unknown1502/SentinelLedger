"""SEC-008: providers never follow a redirect and never read an unbounded response."""
import httpx
import pytest

from app.broker.providers.base import ProviderError
from app.broker.providers.live import AbuseIPDB


async def _fetch(handler):
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=True) as client:
        await AbuseIPDB(client, "test-key").fetch("ip", "203.0.113.9")


async def test_a_redirect_is_not_followed():
    """The API key travels in a header, so following a redirect could hand it to another host."""
    hosts = []

    def handler(request):
        hosts.append(request.url.host)
        return httpx.Response(302, headers={"Location": "https://attacker.example/steal"})

    with pytest.raises(ProviderError) as raised:
        await _fetch(handler)
    assert raised.value.kind == "bad_response" and hosts == ["api.abuseipdb.com"]


async def test_an_oversized_response_is_refused():
    with pytest.raises(ProviderError) as raised:
        await _fetch(lambda request: httpx.Response(200, content=b" " * (AbuseIPDB.max_body + 1)))
    assert raised.value.kind == "bad_response"
