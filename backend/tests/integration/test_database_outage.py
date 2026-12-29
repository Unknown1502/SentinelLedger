"""A database that cannot be reached is a temporary condition (503), not a fault in the request (500)."""
import pytest
from sqlalchemy.exc import ProgrammingError

from app.cases import queries
from app.db.session import make_engine, make_sessionmaker
from tests.integration.test_api import API, generic


@pytest.mark.parametrize("method, path, body, role", [
    ("POST", "/ingest", {"source": "generic", "alert": generic()}, "ingest"),
    ("GET", "/cases", None, "viewer"),
])
async def test_unreachable_database_answers_503(api, database_url, method, path, body, role):
    state = api.app.state.sentinel
    nowhere = make_engine(database_url.rsplit("@", 1)[0] + "@127.0.0.1:1/nothing_test")
    working, state.db = state.db, make_sessionmaker(nowhere)
    try:
        response = await api.request(method, f"{API}{path}", json=body, headers=api.auth(role))
    finally:
        state.db = working
        await nowhere.dispose()
    assert response.status_code == 503, response.text
    assert response.json()["error"]["code"] == "unavailable"
    assert "127.0.0.1" not in response.text  # nothing about the database leaves the service


async def test_a_bad_statement_is_still_500(api, monkeypatch):
    """Only unavailability is temporary. A programming error must not invite retries."""
    async def broken(*_, **__):
        raise ProgrammingError("SELECT nonsense", {}, Exception("syntax error"))

    monkeypatch.setattr(queries, "list_cases", broken)
    response = await api.get(f"{API}/cases", headers=api.auth("viewer"))
    assert response.status_code == 500 and "nonsense" not in response.text
