import asyncio

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hroshyky.core.config import Settings
from hroshyky.core.database.engine import create_engine, create_session_factory
from hroshyky.domains.bills.service import BillsService
from hroshyky.domains.rates.service import RatesService
from hroshyky.domains.services import Services
from hroshyky.worker.__main__ import FillRates, run


async def test_worker_stops_without_waiting_for_the_next_tick(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    stop = asyncio.Event()
    task = asyncio.create_task(run(session_factory, stop, interval=60))
    await asyncio.sleep(0.1)
    assert not task.done()

    stop.set()

    await asyncio.wait_for(task, timeout=2)


async def test_worker_survives_a_database_outage(
    settings: Settings, caplog: pytest.LogCaptureFixture
) -> None:
    engine = create_engine(settings.model_copy(update={"db_host": "127.0.0.1", "db_port": 1}))
    stop = asyncio.Event()
    task = asyncio.create_task(run(create_session_factory(engine), stop, interval=0.05))
    await asyncio.sleep(0.5)

    assert not task.done()
    assert caplog.text.count("Database is unavailable") >= 2

    stop.set()
    await asyncio.wait_for(task, timeout=2)
    await engine.dispose()


async def test_worker_survives_a_failing_job(
    session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    attempts = []
    tried_again = asyncio.Event()

    async def fail(_: BillsService) -> bool:
        attempts.append(1)
        if len(attempts) == 2:
            tried_again.set()
        raise RuntimeError

    monkeypatch.setattr(BillsService, "retry_next", fail)
    stop = asyncio.Event()
    task = asyncio.create_task(run(session_factory, stop, interval=0.01))
    await asyncio.wait_for(tried_again.wait(), timeout=2)

    stop.set()
    await asyncio.wait_for(task, timeout=2)
    assert "A job failed" in caplog.text


async def test_worker_asks_for_rates_less_often_when_there_are_none(
    services: Services, monkeypatch: pytest.MonkeyPatch
) -> None:
    answers = [True, False, True]

    async def fill_missing(_: RatesService) -> bool:
        return answers.pop(0)

    monkeypatch.setattr(RatesService, "fill_missing", fill_missing)
    fill = FillRates()
    for _ in range(5):
        await fill(services)

    assert answers == [True]
