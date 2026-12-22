import asyncio
import os
import subprocess
import sys
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import asyncpg
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from hroshyky.core.config import Settings
from hroshyky.core.database.engine import create_engine, create_session_factory
from hroshyky.domains.bills.ekasa import Ekasa
from hroshyky.domains.rates.nbu import Nbu
from hroshyky.domains.services import Services
from hroshyky.domains.users.enums import Language
from hroshyky.domains.users.models import User
from tests.rates import FakeNbu
from tests.receipts import FakeEkasa

ROOT = Path(__file__).parent.parent
TEST_DB = "hroshyky_test"


def alembic(*args: str) -> subprocess.CompletedProcess[str]:
    """Run Alembic the way a deployment does, but on the test database."""
    return subprocess.run(  # noqa: S603
        [sys.executable, "-m", "alembic", *args],
        cwd=ROOT,
        env={**os.environ, "DB_NAME": TEST_DB},
        capture_output=True,
        text=True,
        check=False,
    )


async def _recreate_database(settings: Settings) -> None:
    connection = await asyncpg.connect(
        host=settings.db_host,
        port=settings.db_port,
        user=settings.db_user,
        password=settings.db_password.get_secret_value(),
        database="postgres",
    )
    try:
        await connection.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
        await connection.execute(f"CREATE DATABASE {TEST_DB}")
    finally:
        await connection.close()


@pytest.fixture(scope="session")
def settings() -> Iterator[Settings]:
    """Settings for a fresh, migrated `hroshyky_test`. The development database is not touched."""
    base = Settings()
    asyncio.run(_recreate_database(base))
    result = alembic("upgrade", "head")
    assert result.returncode == 0, result.stderr
    yield base.model_copy(update={"db_name": TEST_DB})


@pytest.fixture
async def engine(settings: Settings) -> AsyncIterator[AsyncEngine]:
    engine = create_engine(settings)
    yield engine
    await engine.dispose()


@pytest.fixture
async def session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Sessions on empty tables."""
    async with engine.begin() as connection:
        await connection.execute(text("TRUNCATE users, exchange_rates RESTART IDENTITY CASCADE"))
    return create_session_factory(engine)


@pytest.fixture
async def services(session_factory: async_sessionmaker[AsyncSession]) -> AsyncIterator[Services]:
    async with session_factory() as session:
        yield Services.from_session(session)


@pytest.fixture(autouse=True)
def ekasa(monkeypatch: pytest.MonkeyPatch) -> FakeEkasa:
    """No test talks to the real one."""
    fake = FakeEkasa()
    monkeypatch.setattr(Ekasa, "find", lambda _, code: fake.find(code))
    return fake


@pytest.fixture(autouse=True)
def nbu(monkeypatch: pytest.MonkeyPatch) -> FakeNbu:
    """No test talks to the real one."""
    fake = FakeNbu()
    monkeypatch.setattr(Nbu, "find", lambda _, first, last: fake.find(first, last))
    return fake


async def register(services: Services, telegram_id: int, language: Language = Language.EN) -> User:
    """An ordinary account, invited by an owner whose Telegram ID is 1000."""
    owner = await services.users.get_by_telegram_id(1000)
    if owner is None:
        code = (await services.invitations.create_for_owner()).code
        owner = await services.users.join_with_telegram(code, 1000, "Owner", Language.EN)
    code = (await services.invitations.create(owner)).code
    return await services.users.join_with_telegram(code, telegram_id, "Test", language)


@pytest.fixture
async def user(services: Services) -> User:
    return await register(services, 1)
