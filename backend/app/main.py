"""Application wiring. Startup fails loudly on unsafe settings or an unmigrated database."""
import asyncio
import logging
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import httpx
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi import FastAPI
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool
from sqlalchemy import text

from app.api import errors
from app.api.auth import RateLimiter
from app.api.middleware import BodyLimit, RequestContext
from app.api.routes import router
from app.broker.factory import build_broker
from app.config import Settings, get_settings
from app.db.migrate import checkpoint_dsn
from app.db.session import make_engine, make_sessionmaker
from app.logging_setup import configure
from app.security.content import Profiles
from app.services import benchmark
from app.services.llm import make_llm
from app.services.worker import Worker

log = logging.getLogger("sentinel.app")
VERSION = "0.1.0"


@dataclass
class AppState:
    settings: Settings
    tokens: list
    limiter: RateLimiter
    db: object
    broker: object
    investigator: object
    skeptic: object
    worker: Worker
    started_at: datetime
    checkpointer: object = None
    background: set = field(default_factory=set)


def schema_head() -> str:
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "alembic"))
    return ScriptDirectory.from_config(config).get_current_head()


async def schema_problem(db) -> str | None:
    async with db() as s:
        if not await s.scalar(text("SELECT to_regclass('alembic_version') IS NOT NULL")):
            return "database is not migrated"
        if await s.scalar(text("SELECT version_num FROM alembic_version")) != schema_head():
            return "database schema is not at the expected revision"
        if not await s.scalar(text("SELECT to_regclass('checkpoints') IS NOT NULL")):
            return "checkpoint tables are missing"
    return None


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure()
        if not settings.database_url:
            raise ValueError("DATABASE_URL is not set")
        tokens = settings.tokens()
        if not tokens:
            raise ValueError("SENTINEL_API_TOKENS is empty; set at least one name:role:token")
        engine = make_engine(settings.database_url, pool_size=10, max_overflow=10)
        db = make_sessionmaker(engine)
        client = httpx.AsyncClient(timeout=10.0)
        pool = AsyncConnectionPool(
            checkpoint_dsn(settings.database_url), min_size=1, max_size=4, open=False,
            kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
            check=AsyncConnectionPool.check_connection)
        stop, tasks = asyncio.Event(), []
        try:
            if problem := await schema_problem(db):
                raise RuntimeError(f"{problem}; run: python -m app.db.migrate")
            await pool.open(wait=True, timeout=10)
            broker = build_broker(db, settings, client)
            profiles = Profiles.load(settings.autoclose_profiles)  # a wrong file stops startup
            investigator = make_llm(settings.llm_provider, settings.investigator_model, settings, client)
            skeptic = make_llm(settings.skeptic_provider or settings.llm_provider,
                               settings.skeptic_model or settings.investigator_model, settings, client)
            checkpointer = AsyncPostgresSaver(pool)

            def new_worker():
                return Worker(db, checkpointer, broker, investigator, skeptic,
                              min_confidence=settings.policy_min_confidence,
                              input_usd_per_mtok=settings.llm_input_usd_per_mtok,
                              output_usd_per_mtok=settings.llm_output_usd_per_mtok, profiles=profiles)

            workers = [new_worker() for _ in range(max(1, settings.worker_concurrency))]
            app.state.sentinel = AppState(
                settings, tokens, RateLimiter(settings.api_rate_per_minute), db, broker, investigator, skeptic,
                workers[0], datetime.now(timezone.utc), checkpointer)
            await benchmark.fail_interrupted(db)
            if settings.worker_enabled:
                tasks = [asyncio.create_task(w.run_forever(stop)) for w in workers]
            log.info("started", extra={
                "env": settings.app_env, "provider_mode": settings.provider_mode,
                "providers_configured": sorted(n for n, p in broker.providers.items() if p.configured),
                "investigator": getattr(investigator, "name", None), "skeptic": getattr(skeptic, "name", None),
                "autoclose_profiles": len(profiles), "workers": len(tasks)})
            if settings.provider_mode == "sim" or "simulator" in (settings.llm_provider, settings.skeptic_provider):
                log.warning("simulation_active: results are not real intelligence or model output")
            yield
        finally:
            stop.set()
            if state := getattr(app.state, "sentinel", None):
                tasks += list(state.background)
            if tasks:
                _, pending = await asyncio.wait(tasks, timeout=20)
                for task in pending:
                    task.cancel()  # the lease expires and another worker resumes from the checkpoint
                await asyncio.gather(*pending, return_exceptions=True)
            await pool.close()
            await client.aclose()
            await engine.dispose()

    app = FastAPI(title="SentinelLedger", version=VERSION, lifespan=lifespan, docs_url=None, redoc_url=None)
    errors.install(app)
    app.include_router(router)
    app.add_middleware(BodyLimit, max_bytes=settings.max_body_bytes)
    app.add_middleware(RequestContext)  # added last, so it runs first

    @app.get("/healthz")
    async def healthz():
        return {"status": "ok"}

    @app.get("/readyz")
    async def readyz():
        try:
            problem = await schema_problem(app.state.sentinel.db)
        except Exception:
            log.exception("readiness_failed")
            problem = "database unavailable"
        if problem:
            return errors.error_response(503, problem)
        return {"status": "ready", "version": VERSION}

    return app
