"""TEST-005 .. TEST-011. HTTP is faked with httpx.MockTransport; limits and cache are real PostgreSQL."""
import asyncio

import httpx
import pytest
from sqlalchemy import select, text

from app.broker.providers.live import AbuseIPDB, VirusTotal, VulnCheckC2, VulnCheckKEV
from app.broker.quota_broker import Limit, QuotaBroker
from app.cases import health
from app.db.models import ApiQuotaState, ProviderRequestLog

IP = "185.220.101.5"


def abuse_ok(score=90):
    return httpx.Response(200, json={"data": {"ipAddress": IP, "abuseConfidenceScore": score, "totalReports": 12,
                                               "lastReportedAt": "2026-12-26T00:00:00+00:00"}})


class Api:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.requests = []

    def __call__(self, request):
        self.requests.append(request)
        item = self.responses[min(len(self.requests), len(self.responses)) - 1]
        if isinstance(item, Exception):
            raise item
        return item


async def no_sleep(_):
    return None


def make_broker(db, api, limits=None, key="k" * 20, **kw):
    client = httpx.AsyncClient(transport=httpx.MockTransport(api))
    provider = AbuseIPDB(client, key)
    return QuotaBroker(db, {"abuseipdb": provider}, limits or {}, namespace="live", sleep=no_sleep, **kw)


async def test_success_returns_evidence_with_provenance(db):
    api = Api(abuse_ok())
    record = await make_broker(db, api).lookup("abuseipdb", "ip", IP)
    assert record["verdict"] == "malicious" and not record["degraded"] and record["confidence"] == 90
    assert record["evidence_id"].startswith("ev-") and len(record["response_digest"]) == 64
    assert api.requests[0].headers["Key"] == "k" * 20 and api.requests[0].url.params["ipAddress"] == IP


async def test_cache_hit_avoids_a_second_call_and_expiry_refetches(db):
    api = Api(abuse_ok())
    broker = make_broker(db, api)
    first = await broker.lookup("abuseipdb", "ip", IP)
    second = await broker.lookup("abuseipdb", "ip", IP)
    assert second["from_cache"] and second["evidence_id"] == first["evidence_id"] and len(api.requests) == 1
    async with db() as s, s.begin():
        await s.execute(text("UPDATE ioc_cache SET expires_at = now() - interval '1 second'"))
    third = await broker.lookup("abuseipdb", "ip", IP)
    assert not third["from_cache"] and len(api.requests) == 2


@pytest.mark.parametrize("failure", [httpx.ReadTimeout("slow"), httpx.Response(502)])
async def test_timeouts_and_5xx_are_retried_twice_then_degrade(db, failure):
    api = Api(failure)
    record = await make_broker(db, api).lookup("abuseipdb", "ip", IP)
    assert record["degraded"] and record["verdict"] == "unknown" and len(api.requests) == 3


async def test_a_retry_can_succeed(db):
    api = Api(httpx.Response(503), abuse_ok())
    record = await make_broker(db, api).lookup("abuseipdb", "ip", IP)
    assert not record["degraded"] and len(api.requests) == 2


async def test_429_is_not_retried_and_retry_after_blocks_later_calls(db):
    api = Api(httpx.Response(429, headers={"Retry-After": "120"}))
    broker = make_broker(db, api)
    first = await broker.lookup("abuseipdb", "ip", IP)
    second = await broker.lookup("abuseipdb", "ip", "185.220.101.6")
    assert first["degraded_reason"] == "rate_limited" and second["degraded_reason"] == "blocked_by_retry_after"
    assert len(api.requests) == 1


async def test_bad_credentials_open_the_circuit(db):
    api = Api(httpx.Response(401))
    broker = make_broker(db, api)
    assert (await broker.lookup("abuseipdb", "ip", IP))["degraded_reason"] == "auth"
    assert (await broker.lookup("abuseipdb", "ip", "185.220.101.6"))["degraded_reason"] == "circuit_open"
    assert len(api.requests) == 1


async def test_unusable_body_is_degraded_not_clean(db):
    for body in (httpx.Response(200, text="<html>"), httpx.Response(200, json={"data": {}}), httpx.Response(302)):
        async with db() as s, s.begin():
            await s.execute(text("DELETE FROM api_quota_state"))
        record = await make_broker(db, Api(body)).lookup("abuseipdb", "ip", IP)
        assert record["degraded"] and record["verdict"] == "unknown"


async def test_unconfigured_provider_is_degraded_without_calling(db):
    api = Api(abuse_ok())
    record = await make_broker(db, api, key="").lookup("abuseipdb", "ip", IP)
    assert record["degraded_reason"] == "not_configured" and not api.requests


async def test_stale_evidence_is_served_as_degraded_when_quota_is_gone(db):
    api = Api(abuse_ok())
    broker = make_broker(db, api, {"abuseipdb": Limit(per_day=1)})
    await broker.lookup("abuseipdb", "ip", IP)
    async with db() as s, s.begin():
        await s.execute(text("UPDATE ioc_cache SET expires_at = now() - interval '1 second'"))
    record = await broker.lookup("abuseipdb", "ip", IP)
    assert record["degraded"] and record["from_cache"] and record["verdict"] == "malicious"


async def test_concurrent_reservations_never_exceed_the_limit(db):
    api = Api(abuse_ok())
    broker = make_broker(db, api, {"abuseipdb": Limit(windows=((4, 60),))})
    records = await asyncio.gather(*[broker.lookup("abuseipdb", "ip", f"185.220.101.{i}") for i in range(50)])
    assert len(api.requests) == 4
    assert sum(r["degraded_reason"] == "window_limit" for r in records) == 46
    async with db() as s:
        assert len((await s.scalars(select(ProviderRequestLog))).all()) == 4
        assert (await s.get(ApiQuotaState, "abuseipdb")).day_count == 4


async def test_virustotal_requires_terms_acknowledgement(db):
    client = httpx.AsyncClient(transport=httpx.MockTransport(Api(abuse_ok())))
    assert not VirusTotal(client, "key" * 10, acknowledged=False).configured
    assert VirusTotal(client, "key" * 10, acknowledged=True).configured


async def test_health_does_not_credit_a_provider_with_a_call_made_by_one_sharing_its_quota(db):
    """The three VulnCheck indexes share one key and one quota. Only the index asked has been contacted."""
    client = httpx.AsyncClient(transport=httpx.MockTransport(Api(httpx.Response(200, json={"data": []}))))
    providers = {p.name: p for p in (VulnCheckKEV(client, "k" * 20), VulnCheckC2(client, "k" * 20))}
    broker = QuotaBroker(db, providers, {}, namespace="live", sleep=no_sleep)
    await broker.lookup("vulncheck_c2", "ip", IP)

    by_name = {p["name"]: p for p in (await health.providers(broker, None, None))["providers"]}
    assert by_name["vulncheck_c2"]["status"] == "ok"
    assert by_name["vulncheck_kev"]["status"] == "unverified" and by_name["vulncheck_kev"]["last_outcome"] is None
    quota = (await health.quota(broker))["providers"]
    assert [(q["provider"], q["day_used"]) for q in quota] == [("vulncheck", 1)]  # still one shared quota
