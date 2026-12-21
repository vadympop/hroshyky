import asyncio

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from hroshyky.core.config import Settings
from hroshyky.core.database.engine import create_engine
from hroshyky.worker.__main__ import run


async def test_worker_stops_without_waiting_for_the_next_tick(engine: AsyncEngine) -> None:
    stop = asyncio.Event()
    task = asyncio.create_task(run(engine, stop, interval=60))
    await asyncio.sleep(0.1)
    assert not task.done()

    stop.set()

    await asyncio.wait_for(task, timeout=2)


async def test_worker_survives_a_database_outage(
    settings: Settings, caplog: pytest.LogCaptureFixture
) -> None:
    engine = create_engine(settings.model_copy(update={"db_host": "127.0.0.1", "db_port": 1}))
    stop = asyncio.Event()
    task = asyncio.create_task(run(engine, stop, interval=0.05))
    await asyncio.sleep(0.5)

    assert not task.done()
    assert caplog.text.count("Database is unavailable") >= 2

    stop.set()
    await asyncio.wait_for(task, timeout=2)
    await engine.dispose()
