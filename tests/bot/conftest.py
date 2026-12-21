import pytest
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hroshyky.bot.dispatcher import create_dispatcher
from hroshyky.domains.services import Services
from hroshyky.domains.users.enums import Language
from hroshyky.domains.users.models import User
from tests.bot.chat import Chat


@pytest.fixture
def dispatcher(session_factory: async_sessionmaker[AsyncSession]) -> Dispatcher:
    return create_dispatcher(session_factory, MemoryStorage())


@pytest.fixture
async def owner(services: Services) -> User:
    code = (await services.invitations.create_for_owner()).code
    return await services.users.join_with_telegram(code, 1000, "Owner", Language.EN)


@pytest.fixture
async def code(services: Services, owner: User) -> str:
    """The code of a working invitation."""
    return (await services.invitations.create(owner)).code


@pytest.fixture
async def chat(dispatcher: Dispatcher, code: str) -> Chat:
    """A chat with somebody who has just joined in English."""
    chat = Chat(dispatcher)
    await chat.send(f"/start {code}")
    return chat
