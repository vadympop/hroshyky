"""HTTP API. Part 1 only needs a health check; the web panel's endpoints come in Part 2."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Response, status
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from hroshyky.core.config import Settings
from hroshyky.core.database.engine import create_engine, ping

logger = logging.getLogger(__name__)


class Health(BaseModel):
    status: Literal["ok", "error"]
    database: Literal["ok", "unavailable"]


def create_app(settings: Settings) -> FastAPI:
    engine = create_engine(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await engine.dispose()

    app = FastAPI(title="hroshyky", lifespan=lifespan)

    @app.get("/health", responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": Health}})
    async def health(response: Response) -> Health:
        try:
            await ping(engine)
        except (SQLAlchemyError, OSError) as error:
            # The reason goes to the log only: the response is public.
            logger.warning("Health check failed: %s", error)
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
            return Health(status="error", database="unavailable")
        return Health(status="ok", database="ok")

    return app
