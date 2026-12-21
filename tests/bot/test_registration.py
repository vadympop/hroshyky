import pytest
from aiogram import Dispatcher
from aiogram.enums import ChatType
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hroshyky.bot.dispatcher import create_dispatcher
from hroshyky.bot.texts import EN, UK, Texts
from hroshyky.domains.services import Services
from tests.bot.chat import Chat


@pytest.mark.parametrize(
    ("language", "t"), [("uk", UK), ("en", EN), ("en-GB", EN), ("sk", EN), (None, EN)]
)
async def test_start_registers_in_the_telegram_language(
    dispatcher: Dispatcher, services: Services, language: str | None, t: Texts
) -> None:
    chat = Chat(dispatcher, language=language)

    assert await chat.send("/start") == [t.welcome, t.choose_language]
    assert chat.menu == [t.menu_wallets, t.menu_categories, t.menu_language]
    assert chat.labels == ["Українська", "English"]
    assert await services.users.get_by_telegram_id(7) is not None


async def test_second_start_does_not_register_again(chat: Chat) -> None:
    assert await chat.send("/start") == [EN.welcome_back]


async def test_language_can_be_changed(chat: Chat) -> None:
    assert await chat.send(EN.menu_language) == [EN.choose_language]
    assert await chat.tap("Українська") == [UK.language_changed]
    assert chat.menu == [UK.menu_wallets, UK.menu_categories, UK.menu_language]

    # The setting is saved, and buttons of the old keyboard keep working.
    assert await chat.send(EN.menu_language) == [UK.choose_language]


@pytest.mark.parametrize("text", ["/wallets", "hello", EN.menu_wallets, None])
async def test_strangers_are_asked_to_start(dispatcher: Dispatcher, text: str | None) -> None:
    chat = Chat(dispatcher)

    assert await chat.send(text) == [EN.press_start]
    assert await chat.tap_data("wallets:active") == [EN.press_start]


async def test_signup_code(
    session_factory: async_sessionmaker[AsyncSession], services: Services
) -> None:
    chat = Chat(create_dispatcher(session_factory, signup_code="s3cret"))

    assert await chat.send("/start") == [EN.invite_only]
    assert await chat.send("/start wrong") == [EN.invite_only]
    assert await chat.send("/start невірний") == [EN.invite_only]
    assert await services.users.get_by_telegram_id(7) is None

    assert await chat.send("/start s3cret") == [EN.welcome, EN.choose_language]
    # Those who are in do not need the code any more.
    assert await chat.send("/start") == [EN.welcome_back]


async def test_bot_stays_silent_in_groups(dispatcher: Dispatcher, services: Services) -> None:
    chat = Chat(dispatcher, type=ChatType.GROUP)

    await chat.send("/start")

    assert chat.telegram.calls == []
    assert await services.users.get_by_telegram_id(7) is None
