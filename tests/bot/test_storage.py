from collections.abc import AsyncIterator

import pytest
from aiogram import Dispatcher
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hroshyky.bot.dispatcher import create_dispatcher
from hroshyky.bot.utils.storage import create_storage
from hroshyky.bot.utils.texts import EN
from hroshyky.core.config import BotSettings
from tests.bot.chat import Chat, add_wallet, plain

# No real account has this ID, so a development bot on the same Redis is not affected.
TELEGRAM_ID = 999_999_999_999


@pytest.fixture
async def dispatchers(
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[tuple[Dispatcher, Dispatcher]]:
    """The bot before and after a restart."""
    url = BotSettings(bot_token="x", bot_mode="polling").redis_url.get_secret_value()
    before, after = (create_dispatcher(session_factory, create_storage(url)) for _ in range(2))
    yield before, after
    await before.storage.close()
    await after.storage.close()


async def test_dialog_survives_a_restart(
    dispatchers: tuple[Dispatcher, Dispatcher], code: str
) -> None:
    chat = Chat(dispatchers[0], telegram_id=TELEGRAM_ID)
    await chat.send(f"/start {code}")
    await add_wallet(chat, "Tatra", "100")
    await add_wallet(chat, "Mono", "0", currency="UAH")
    await chat.send("/transfer")
    await chat.tap("💳 Tatra")
    await chat.tap("💳 Mono")
    await chat.send("10")

    restarted = Chat(dispatchers[1], telegram_id=TELEGRAM_ID)

    [answer] = await restarted.send("488,50")
    assert "💳 Tatra: -10,00 €\n💳 Mono: +488,50 ₴" in plain(answer)
    assert await restarted.send("hello") == [EN.not_understood]
