"""Background worker. Run with `python -m hroshyky.worker`.

It has no jobs yet. Receipt lookups and daily exchange rates will run from this loop.
"""

import asyncio
import logging
import signal

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from hroshyky.core.config import Settings
from hroshyky.core.database.engine import create_engine, ping
from hroshyky.core.log import setup_logging

logger = logging.getLogger("hroshyky.worker")

INTERVAL_SECONDS = 30.0


async def run(engine: AsyncEngine, stop: asyncio.Event, interval: float = INTERVAL_SECONDS) -> None:
    """Tick until `stop` is set. A database outage is logged and retried on the next tick."""
    while not stop.is_set():
        try:
            await ping(engine)
        except (SQLAlchemyError, OSError) as error:
            logger.warning("Database is unavailable, retrying in %s s: %s", interval, error)
        try:
            async with asyncio.timeout(interval):
                await stop.wait()
        except TimeoutError:
            pass


async def main() -> None:
    settings = Settings()
    setup_logging(settings.log_level)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signal_number in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(signal_number, stop.set)

    engine = create_engine(settings)
    logger.info("Worker started")
    try:
        await run(engine, stop)
    finally:
        await engine.dispose()
    logger.info("Worker stopped")


if __name__ == "__main__":
    asyncio.run(main())
