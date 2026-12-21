import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramNetworkError
from aiogram.methods import GetMe
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hroshyky.bot.owner_link import create_owner_link
from hroshyky.domains.invitations.models import Invitation
from hroshyky.domains.services import Services
from hroshyky.domains.users.enums import Language
from tests.bot.chat import BOT_NAME, RecordingSession


async def test_link_makes_an_owner(services: Services) -> None:
    link = await create_owner_link(Bot("1:test", session=RecordingSession()), services)

    address, code = link.split("?start=")
    assert address == f"https://t.me/{BOT_NAME}"
    assert (await services.users.join_with_telegram(code, 1, "Test", Language.EN)).is_owner


async def test_nothing_is_created_when_telegram_is_unreachable(
    session_factory: async_sessionmaker[AsyncSession], services: Services
) -> None:
    telegram = RecordingSession()
    telegram.error = TelegramNetworkError(GetMe(), "unreachable")

    with pytest.raises(TelegramNetworkError):
        await create_owner_link(Bot("1:test", session=telegram), services)

    async with session_factory() as session:
        assert await session.scalar(select(func.count()).select_from(Invitation)) == 0
