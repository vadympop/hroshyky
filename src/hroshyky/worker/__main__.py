"""Background worker. Run with `python -m hroshyky.worker`.

It asks eKasa again for the receipts that were not there yet, one receipt at a time. Daily
exchange rates will run from this loop too.
"""

import asyncio
import logging

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hroshyky.core.config import Settings
from hroshyky.core.database.engine import create_engine, create_session_factory
from hroshyky.core.log import setup_logging
from hroshyky.core.shutdown import stop_on_signal
from hroshyky.domains.services import Services
from hroshyky.worker.consts import INTERVAL_SECONDS

logger = logging.getLogger("hroshyky.worker")


async def run(
    session_factory: async_sessionmaker[AsyncSession],
    stop: asyncio.Event,
    interval: float = INTERVAL_SECONDS,
) -> None:
    """Tick until `stop` is set. What fails is logged and tried again on the next tick."""
    while not stop.is_set():
        try:
            async with session_factory() as session:
                await Services.from_session(session).bills.retry_next()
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
