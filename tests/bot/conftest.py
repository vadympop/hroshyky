import pytest
from aiogram import Dispatcher
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hroshyky.bot.dispatcher import create_dispatcher
from tests.bot.chat import Chat


@pytest.fixture
def dispatcher(session_factory: async_sessionmaker[AsyncSession]) -> Dispatcher:
    return create_dispatcher(session_factory, signup_code="")


@pytest.fixture
async def chat(dispatcher: Dispatcher) -> Chat:
    """A chat with somebody who has just joined in English."""
    chat = Chat(dispatcher)
    await chat.send("/start")
    return chat
