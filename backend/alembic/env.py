import asyncio

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import get_settings
from app.db.models import Base

# LangGraph owns its checkpoint tables; Alembic must not try to drop them.
def include_object(obj, name, type_, reflected, compare_to):
    return not (type_ == "table" and name.startswith("checkpoint"))


def _run(connection):
    context.configure(connection=connection, target_metadata=Base.metadata, include_object=include_object)
    with context.begin_transaction():
        context.run_migrations()


async def _main():
    engine = create_async_engine(context.config.get_main_option("sqlalchemy.url") or get_settings().database_url)
    async with engine.connect() as connection:
        await connection.run_sync(_run)
    await engine.dispose()


asyncio.run(_main())
