"""Alembic environment. The database address comes from the application settings."""

import asyncio

from alembic import context
from sqlalchemy import Connection

import hroshyky.domains.models  # noqa: F401  (registers every table)
from hroshyky.core.config import Settings
from hroshyky.core.database.base_model import Base
from hroshyky.core.database.engine import create_engine


def run_sync(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_online() -> None:
    engine = create_engine(Settings())
    async with engine.connect() as connection:
        await connection.run_sync(run_sync)
    await engine.dispose()


def run_offline() -> None:
    """Print SQL instead of running it (`alembic upgrade head --sql`)."""
    context.configure(
        url=Settings().database_url, target_metadata=Base.metadata, literal_binds=True
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run_offline()
else:
    asyncio.run(run_online())
