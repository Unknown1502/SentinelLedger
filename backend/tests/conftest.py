"""Shared fixtures. Integration tests use a real PostgreSQL named by TEST_DATABASE_URL."""
import asyncio
import os
import sys

import pytest
import pytest_asyncio
from sqlalchemy import text

if sys.platform == "win32":  # psycopg (checkpoints) needs a selector loop
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

TEST_DB = os.environ.get("TEST_DATABASE_URL", "")


@pytest.fixture(scope="session")
def database_url():
    if not TEST_DB:
        pytest.fail("TEST_DATABASE_URL is required for integration tests")
    if not TEST_DB.rsplit("/", 1)[-1].endswith("_test"):
        pytest.fail("refusing to wipe a database whose name does not end in _test")

    async def reset():
        from sqlalchemy.ext.asyncio import create_async_engine

        engine = create_async_engine(TEST_DB)
        async with engine.begin() as conn:
            await conn.execute(text("DROP SCHEMA public CASCADE"))
            await conn.execute(text("CREATE SCHEMA public"))
        await engine.dispose()

    with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
        runner.run(reset())
    from app.db.migrate import migrate

    migrate(TEST_DB)
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    return TEST_DB


@pytest_asyncio.fixture
async def db(database_url):
    """A sessionmaker on an empty database."""
    from app.db.models import Base
    from app.db.session import make_engine, make_sessionmaker

    engine = make_engine(database_url, pool_size=30, max_overflow=40)
    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    async with engine.begin() as conn:
        # Test-only: replica mode skips the append-only triggers so fixtures can clean up.
        await conn.execute(text("SET session_replication_role = replica"))
        await conn.execute(text(f"TRUNCATE {tables}, checkpoints, checkpoint_blobs, checkpoint_writes CASCADE"))
        await conn.execute(text("SET session_replication_role = origin"))
    yield make_sessionmaker(engine)
    await engine.dispose()


@pytest_asyncio.fixture
async def api_factory(db, database_url):
    """Start the application with setting overrides: `async with api_factory(x=1) as api`."""
    from functools import partial

    from tests.api_support import running_app

    return partial(running_app, database_url)


@pytest_asyncio.fixture
async def api(api_factory):
    async with api_factory() as client:
        yield client
