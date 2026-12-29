"""The restricted database role a hosted deployment runs as (deploy/provision_db.py).

It must run the whole workflow and still be unable to rewrite the ledger or switch off the triggers.
"""
import importlib.util
import secrets
import traceback
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError

from app.db.session import make_engine
from tests.samples import generic, wazuh

SCRIPT = Path(__file__).resolve().parents[3] / "deploy" / "provision_db.py"
ROLE = "sentinel_app_test"
API = "/api/v1"


def load_provision():
    spec = importlib.util.spec_from_file_location("provision_db", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
async def app_url(db, database_url):
    password = secrets.token_hex(24)
    provision = load_provision()
    await provision.grant(database_url, ROLE, password)
    yield make_url(database_url).set(username=ROLE, password=password).render_as_string(hide_password=False)
    engine = make_engine(database_url)
    async with engine.begin() as conn:
        await conn.execute(text(f"DROP OWNED BY {ROLE}"))
        await conn.execute(text(f"DROP ROLE {ROLE}"))
    await engine.dispose()


async def test_the_app_runs_the_whole_workflow_as_the_restricted_role(app_url, api_factory):
    from functools import partial

    from tests.api_support import running_app

    async with partial(running_app, app_url)() as api:
        cases = {}
        for name, source, alert in (("routine", "generic", generic()), ("hostile", "wazuh", wazuh())):
            sent = await api.post(f"{API}/ingest", json={"source": source, "alert": alert},
                                  headers=api.auth("ingest"))
            assert sent.status_code == 202, sent.text
            cases[name] = sent.json()["case_id"]
        while await api.worker.process_next():
            pass

        async def get(path):
            return (await api.get(f"{API}{path}", headers=api.auth("viewer"))).json()

        assert (await get(f"/cases/{cases['routine']}"))["status"] == "CLOSED_BENIGN"
        assert (await get(f"/cases/{cases['hostile']}"))["status"] == "AWAITING_APPROVAL"
        decided = await api.post(f"{API}/cases/{cases['hostile']}/approve", headers=api.auth("analyst"),
                                 json={"decision": "escalate", "reason": "Confirmed by the role test."})
        assert decided.status_code == 200, decided.text
        for case_id in cases.values():
            assert (await get(f"/cases/{case_id}/verify-chain"))["valid"]
            assert (await api.get(f"{API}/cases/{case_id}/replay", headers=api.auth("viewer"))).status_code == 200


@pytest.mark.parametrize("statement", [
    "UPDATE ledger_entries SET agent_name = 'x'",
    "DELETE FROM ledger_entries",
    "TRUNCATE ledger_entries",
    "ALTER TABLE ledger_entries DISABLE TRIGGER ALL",
    "DROP TRIGGER cases_closure_needs_record ON cases",
    "SET session_replication_role = replica",
    "CREATE TABLE intruder (id int)",
    "UPDATE alembic_version SET version_num = '0000'",
])
async def test_the_restricted_role_cannot_tamper(app_url, statement):
    engine = make_engine(app_url)
    try:
        with pytest.raises(DBAPIError) as refused:
            async with engine.begin() as conn:
                await conn.execute(text(statement))
        assert any(word in str(refused.value) for word in ("permission denied", "must be owner"))
    finally:
        await engine.dispose()


async def test_an_owner_or_superuser_role_is_refused(db, database_url):
    provision = load_provision()
    owner = make_url(database_url).username
    with pytest.raises(SystemExit, match="refusing"):
        await provision.grant(database_url, owner, secrets.token_hex(24))


@pytest.mark.parametrize(("role", "password"), [("Bad-Role", "a" * 32), ("ok_role", "short"), ("ok_role", "x'" * 20)])
def test_unsafe_role_names_and_passwords_are_refused(role, password):
    with pytest.raises(SystemExit):
        load_provision().check(role, password)


@pytest.fixture
async def scratch_owner(database_url):
    """A database owned by a role that may create roles but is not a superuser, as hosted databases provide."""
    suffix = secrets.token_hex(4)
    owner, app, database = f"owner_{suffix}", f"app_{suffix}", f"prov_{suffix}_test"
    password = secrets.token_hex(24)
    admin = make_engine(database_url).execution_options(isolation_level="AUTOCOMMIT")

    async def run(*statements):
        async with admin.connect() as conn:
            for statement in statements:
                await conn.execute(text(statement))

    await run(f"CREATE ROLE {owner} LOGIN CREATEROLE PASSWORD '{password}'", f"CREATE DATABASE {database} OWNER {owner}")
    url = make_url(database_url).set(username=owner, password=password, database=database)
    yield url.render_as_string(hide_password=False), owner, app, run
    await run(f"DROP DATABASE {database} WITH (FORCE)", f"DROP ROLE IF EXISTS {app}", f"DROP ROLE {owner}")
    await admin.dispose()


async def test_provisioning_can_be_run_again_by_an_owner_who_is_not_superuser(scratch_owner):
    url, _, app, _ = scratch_owner
    provision = load_provision()
    await provision.grant(url, app, secrets.token_hex(24))
    changed = secrets.token_hex(24)
    await provision.grant(url, app, changed)
    engine = make_engine(make_url(url).set(username=app, password=changed).render_as_string(hide_password=False))
    async with engine.connect() as conn:
        assert await conn.scalar(text("SELECT current_user")) == app
    await engine.dispose()


async def test_a_failed_provision_does_not_show_the_password(scratch_owner):
    url, owner, app, run = scratch_owner
    await run(f"ALTER ROLE {owner} NOCREATEROLE")
    password = secrets.token_hex(24)
    with pytest.raises(BaseException) as failed:
        await load_provision().grant(url, app, password)
    shown = "".join(traceback.format_exception(failed.value))
    assert "permission denied" in shown
    assert password not in shown


async def test_an_existing_role_with_extra_rights_is_refused(scratch_owner, database_url):
    url, _, app, run = scratch_owner
    await run(f"CREATE ROLE {app} LOGIN CREATEDB")
    superuser = make_url(database_url).set(database=make_url(url).database).render_as_string(hide_password=False)
    with pytest.raises(SystemExit, match="refusing"):
        await load_provision().grant(superuser, app, secrets.token_hex(24))
