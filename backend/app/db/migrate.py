"""Run database migrations, then create LangGraph's checkpoint tables."""
import asyncio
import sys
from pathlib import Path

from alembic import command
from alembic.config import Config
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.config import get_settings


def checkpoint_dsn(url: str) -> str:
    return url.replace("postgresql+asyncpg://", "postgresql://", 1)


async def _setup_checkpoints(url: str) -> None:
    async with AsyncPostgresSaver.from_conn_string(checkpoint_dsn(url)) as saver:
        await saver.setup()


def migrate(url: str) -> None:
    if not url:
        raise ValueError("DATABASE_URL is not set")
    config = Config(str(Path(__file__).resolve().parents[2] / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    command.upgrade(config, "head")
    if sys.platform == "win32":  # psycopg needs a selector loop on Windows
        asyncio.run(_setup_checkpoints(url), loop_factory=asyncio.SelectorEventLoop)
    else:
        asyncio.run(_setup_checkpoints(url))


if __name__ == "__main__":
    migrate(get_settings().database_url)
    print("database is at head")
