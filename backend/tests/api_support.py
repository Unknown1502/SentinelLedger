"""Run the real application in-process for HTTP tests."""
from contextlib import asynccontextmanager
from pathlib import Path

import httpx

from app.config import Settings
from app.main import create_app

# Throwaway values that exist only inside the test process.
TOKENS = {role: f"test-{role}-4f9a1c7e2b8d6035a1e9c4f7b2d8" for role in ("ingest", "viewer", "analyst", "admin")}
NAMES = {"ingest": "collector", "viewer": "vic", "analyst": "ana", "admin": "adam"}
PROFILES = str(Path(__file__).with_name("autoclose_profiles.json"))


def make_settings(database_url: str, **over) -> Settings:
    values = dict(
        app_env="test", database_url=database_url, provider_mode="sim", llm_provider="simulator",
        worker_enabled=False, autoclose_profiles=PROFILES, sentinel_api_tokens=",".join(f"{NAMES[r]}:{r}:{t}" for r, t in TOKENS.items()))
    return Settings(_env_file=None, **{**values, **over})


class Client(httpx.AsyncClient):
    app = None

    @property
    def worker(self):
        return self.app.state.sentinel.worker

    def auth(self, role: str) -> dict:
        return {"Authorization": f"Bearer {TOKENS[role]}"}


@asynccontextmanager
async def running_app(database_url: str, **over):
    app = create_app(make_settings(database_url, **over))
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with Client(transport=transport, base_url="http://test") as client:
            client.app = app
            yield client
