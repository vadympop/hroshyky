"""Background worker. Run with `python -m hroshyky.worker`.

It asks eKasa again for the receipts that were not there yet, one receipt at a time, and gives
hryvnia entries the exchange rate of their day.
"""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hroshyky.core.config import Settings
from hroshyky.core.database.engine import create_engine, create_session_factory
from hroshyky.core.log import setup_logging
from hroshyky.core.shutdown import stop_on_signal
from hroshyky.domains.services import Services
from hroshyky.worker.consts import INTERVAL_SECONDS, RATES_RETRY_SECONDS

logger = logging.getLogger("hroshyky.worker")

type Job = Callable[[Services], Awaitable[object]]


async def retry_receipt(services: Services) -> None:
    await services.bills.retry_next()


class FillRates:
    """Leaves the bank alone for a while when some rates are still missing."""

    def __init__(self) -> None:
        self._not_before = 0.0

    async def __call__(self, services: Services) -> None:
        if time.monotonic() < self._not_before:
            return
        if not await services.rates.fill_missing():
            self._not_before = time.monotonic() + RATES_RETRY_SECONDS


async def run(
    session_factory: async_sessionmaker[AsyncSession],
    stop: asyncio.Event,
    interval: float = INTERVAL_SECONDS,
) -> None:
    """Tick until `stop` is set. What fails is logged and tried again on the next tick."""
    jobs: list[Job] = [retry_receipt, FillRates()]
    while not stop.is_set():
        for job in jobs:
            try:
                async with session_factory() as session:
                    await job(Services.from_session(session))
            except (SQLAlchemyError, OSError) as error:
                logger.warning("Database is unavailable, retrying in %s s: %s", interval, error)
            except Exception:
                logger.exception("A job failed")
        try:
            async with asyncio.timeout(interval):
                await stop.wait()
        except TimeoutError:
            pass


async def main() -> None:
    settings = Settings()
    setup_logging(settings.log_level)
    stop = stop_on_signal()
    engine = create_engine(settings)
    logger.info("Worker started")
    try:
        await run(create_session_factory(engine), stop)
    finally:
        await engine.dispose()
    logger.info("Worker stopped")


if __name__ == "__main__":
    asyncio.run(main())
