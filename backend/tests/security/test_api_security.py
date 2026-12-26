"""TEST-020, TEST-021 and SEC-001..004, 012: what an unauthorised or hostile client gets."""
import json
import uuid

import pytest

from app.logging_setup import JsonFormatter
from app.main import create_app
from tests.api_support import TOKENS, make_settings
from tests.samples import generic, wazuh

API = "/api/v1"


async def test_every_api_route_requires_a_token(api):
    paths = {p: ops for p, ops in api.app.openapi()["paths"].items() if p.startswith(API)}
    assert len(paths) >= 12
    for template, operations in paths.items():
        path = template.replace("{case_id}", str(uuid.uuid4())).replace("{run_id}", str(uuid.uuid4()))
        for method in operations:
            response = await api.request(method.upper(), path, json={})
            assert response.status_code == 401, f"{method} {path}"


async def test_errors_carry_a_request_id_and_no_detail(api):
    response = await api.get(f"{API}/cases", headers={"Authorization": "Bearer " + "x" * 40,
                                                      "X-Request-ID": "abc-123"})
    body = response.json()["error"]
    assert response.status_code == 401 and body["code"] == "unauthorized"
    assert body["request_id"] == response.headers["X-Request-ID"] == "abc-123"


async def test_a_hostile_request_id_is_replaced(api):
    response = await api.get("/healthz", headers={"X-Request-ID": "a b<script>" + "x" * 200})
    assert "<" not in response.headers["X-Request-ID"] and len(response.headers["X-Request-ID"]) == 36


@pytest.mark.parametrize("role, method, path, expected", [
    ("ingest", "GET", "/cases", 403),
    ("ingest", "GET", "/stats", 403),
    ("ingest", "GET", "/me", 200),
    ("viewer", "POST", "/ingest", 403),
    ("analyst", "POST", "/ingest", 403),
    ("viewer", "GET", "/cases", 200),
    ("admin", "GET", "/cases", 200),
])
async def test_role_matrix(api, role, method, path, expected):
    response = await api.request(method, API + path, json={"source": "generic", "alert": generic()},
                                 headers=api.auth(role))
    assert response.status_code == expected


@pytest.mark.parametrize("role", ["ingest", "viewer"])
async def test_only_analysts_and_admins_can_decide(api, role):
    created = await api.post(f"{API}/ingest", json={"source": "wazuh", "alert": wazuh()}, headers=api.auth("ingest"))
    case_id = created.json()["case_id"]
    await api.worker.process_next()
    response = await api.post(f"{API}/cases/{case_id}/approve",
                              json={"decision": "approve_containment", "reason": "a long enough reason"},
                              headers=api.auth(role))
    assert response.status_code == 403
    detail = (await api.get(f"{API}/cases/{case_id}", headers=api.auth("viewer"))).json()
    assert detail["status"] == "AWAITING_APPROVAL"


@pytest.mark.parametrize("body", [
    {"decision": "approve_containment", "reason": "a long enough reason", "actor": "someone-else"},
    {"decision": "delete_everything", "reason": "a long enough reason"},
    {"decision": "escalate", "reason": "short"},
    {"decision": "escalate", "reason": "x" * 2001},
])
async def test_decision_bodies_are_strict(api, body):
    response = await api.post(f"{API}/cases/{uuid.uuid4()}/approve", json=body, headers=api.auth("analyst"))
    assert response.status_code == 422


async def test_raw_payload_is_only_shown_to_analysts(api):
    created = await api.post(f"{API}/ingest", json={"source": "generic", "alert": generic()},
                             headers=api.auth("ingest"))
    path = f"{API}/cases/{created.json()['case_id']}"
    assert "raw_payload" not in (await api.get(path, headers=api.auth("viewer"))).json()["alerts"][0]
    assert "raw_payload" in (await api.get(path, headers=api.auth("analyst"))).json()["alerts"][0]


async def test_oversized_bodies_are_refused_with_or_without_a_length_header(api):
    headers = {**api.auth("ingest"), "Content-Type": "application/json"}
    big = json.dumps({"source": "generic", "alert": generic(fields={"x": ["y" * 1000] * 400})}).encode()
    assert (await api.post(f"{API}/ingest", content=big, headers=headers)).status_code == 413

    async def chunks():
        for start in range(0, len(big), 65536):
            yield big[start:start + 65536]

    response = await api.post(f"{API}/ingest", content=chunks(), headers=headers)
    assert response.status_code == 413 and response.json()["error"]["code"] == "payload_too_large"


@pytest.mark.parametrize("content", [
    b'{"source":"generic","alert":' + b"[" * 100_000,
    b"not json",
    b'{"source":"generic","alert":{"title":"secret-marker-123"}}',
    b'{"source":"syslog","alert":{}}',
    b'{"source":"generic","alert":{},"extra":1}',
])
async def test_malformed_input_is_a_clean_client_error(api, content):
    response = await api.post(f"{API}/ingest", content=content,
                              headers={**api.auth("ingest"), "Content-Type": "application/json"})
    assert response.status_code in (400, 422)
    assert "error" in response.json() and "secret-marker-123" not in response.text
    assert "Traceback" not in response.text


async def test_each_token_is_rate_limited(api_factory):
    async with api_factory(api_rate_per_minute=3) as api:
        codes = [(await api.get(f"{API}/me", headers=api.auth("viewer"))).status_code for _ in range(4)]
        assert codes == [200, 200, 200, 429]
        assert (await api.get(f"{API}/me", headers=api.auth("analyst"))).status_code == 200


async def test_token_guessing_is_throttled(api_factory):
    async with api_factory(api_rate_per_minute=3) as api:
        headers = {"Authorization": "Bearer " + "z" * 40}
        codes = [(await api.get(f"{API}/me", headers=headers)).status_code for _ in range(4)]
        assert codes == [401, 401, 401, 429]


@pytest.mark.parametrize("tokens", [
    "", "bob:admin:short", "bob:admin:replace-me-replace-me-replace-me-replace", "bob:root:" + "a1b2c3d4" * 5,
])
async def test_weak_or_missing_tokens_stop_startup(database_url, tokens):
    app = create_app(make_settings(database_url, sentinel_api_tokens=tokens))
    with pytest.raises(ValueError):
        async with app.router.lifespan_context(app):
            pass


@pytest.mark.parametrize("unsafe", [
    {"provider_mode": "sim"}, {"llm_provider": "simulator"}, {"skeptic_provider": "simulator"},
    {"simulate_vt_429": True},
])
def test_production_refuses_simulators_and_failure_switches(unsafe):
    from app.config import Settings

    with pytest.raises(ValueError):
        Settings(_env_file=None, app_env="production", **unsafe)


async def test_there_is_no_built_in_database_address(database_url):
    """A forgotten DATABASE_URL must stop startup, not connect somewhere with a guessed password."""
    from app.config import Settings
    from app.db.migrate import migrate

    assert Settings.model_fields["database_url"].default == ""
    app = create_app(make_settings(""))
    with pytest.raises(ValueError, match="DATABASE_URL"):
        async with app.router.lifespan_context(app):
            pass
    with pytest.raises(ValueError, match="DATABASE_URL"):
        migrate("")


async def test_control_characters_in_a_decision_reason_are_removed(api):
    created = await api.post(f"{API}/ingest", json={"source": "wazuh", "alert": wazuh()}, headers=api.auth("ingest"))
    path = f"{API}/cases/{created.json()['case_id']}"
    await api.worker.process_next()
    headers = {**api.auth("analyst"), "Content-Type": "application/json"}

    empty = b'{"decision":"escalate","reason":"' + rb"\u0000" * 20 + b'"}'
    assert (await api.post(f"{path}/approve", content=empty, headers=headers)).status_code == 422

    body = rb'{"decision":"escalate","reason":"needs a second\u0000 look \ud800 today"}'
    response = await api.post(f"{path}/approve", content=body, headers=headers)
    assert response.status_code == 200, response.text
    assert "\x00" not in response.json()["reason"] and "second look" in response.json()["reason"]
    assert (await api.get(f"{path}/verify-chain", headers=api.auth("viewer"))).json()["valid"]


async def test_logs_hold_no_tokens_or_alert_content(api, caplog):
    """NFR-004. Every line the service logs for an investigated alert, rendered as it would be written."""
    alert = wazuh()
    alert["data"]["command"] = "curl -u admin:log-marker-9f3a https://203.0.113.9/"
    with caplog.at_level("INFO", logger="sentinel"):
        await api.post(f"{API}/ingest", json={"source": "wazuh", "alert": alert}, headers=api.auth("ingest"))
        await api.worker.process_next()
        await api.get(f"{API}/me", headers={"Authorization": "Bearer guessed-token-" + "q" * 32})
    written = "\n".join(JsonFormatter().format(r) for r in caplog.records if r.name.startswith("sentinel"))
    assert "ledger_head" in written and "request" in written
    for secret in (*TOKENS.values(), "guessed-token-", "log-marker-9f3a"):
        assert secret not in written
