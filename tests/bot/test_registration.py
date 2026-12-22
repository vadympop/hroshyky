import pytest
from aiogram import Dispatcher
from aiogram.enums import ChatType

from hroshyky.bot.utils.texts import EN, UK, Texts
from hroshyky.domains.invitations.exceptions import InvalidInvitationError
from hroshyky.domains.services import Services
from tests.bot.chat import Chat


@pytest.mark.parametrize(
    ("language", "t"), [("uk", UK), ("en", EN), ("en-GB", EN), ("sk", EN), (None, EN)]
)
async def test_start_registers_in_the_telegram_language(
    dispatcher: Dispatcher, services: Services, code: str, language: str | None, t: Texts
) -> None:
    chat = Chat(dispatcher, language=language)

    assert await chat.send(f"/start {code}") == [t.welcome, t.choose_language]
    assert {t.menu_expense, t.menu_wallets, t.menu_language} <= set(chat.menu)
    assert t.menu_invitations not in chat.menu
    assert chat.labels == ["Українська", "English"]
    assert await services.users.get_by_telegram_id(7) is not None


async def test_second_start_does_not_register_again(chat: Chat) -> None:
    assert await chat.send("/start") == [EN.welcome_back]


async def test_language_can_be_changed(chat: Chat) -> None:
    assert await chat.send(EN.menu_language) == [EN.choose_language]
    assert await chat.tap("Українська") == [UK.language_changed]
    assert UK.menu_language in chat.menu

    # The setting is saved, and buttons of the old keyboard keep working.
    assert await chat.send(EN.menu_wallets) == [UK.no_wallets]


@pytest.mark.parametrize("text", ["/wallets", "hello", EN.menu_wallets, None])
async def test_strangers_are_asked_to_start(dispatcher: Dispatcher, text: str | None) -> None:
    chat = Chat(dispatcher)

    assert await chat.send(text) == [EN.press_start]
    assert await chat.tap_data("wallets:active") == [EN.press_start]


async def test_nobody_joins_without_a_working_invitation(
    dispatcher: Dispatcher, services: Services, code: str
) -> None:
    refused = [EN.errors[InvalidInvitationError]]
    chat = Chat(dispatcher)

    assert await chat.send("/start") == [EN.invite_only]
    assert await chat.send("/start wrong") == refused
    assert await chat.send("/start невірний") == refused
    assert await services.users.get_by_telegram_id(7) is None

    assert await chat.send(f"/start {code}") == [EN.welcome, EN.choose_language]
    # Opening the same link again is harmless for the person who joined, useless for others.
    assert await chat.send(f"/start {code}") == [EN.welcome_back]
    assert await Chat(dispatcher, telegram_id=8).send(f"/start {code}") == refused


async def test_link_from_the_server_promotes_an_existing_account(
    chat: Chat, services: Services
) -> None:
    link = await services.invitations.create_for_owner()

    assert await chat.send(f"/start {link.code}") == [EN.became_owner]
    assert await chat.send(f"/start {link.code}") == [EN.welcome_back]


async def test_bot_stays_silent_in_groups(
    dispatcher: Dispatcher, services: Services, code: str
) -> None:
    chat = Chat(dispatcher, type=ChatType.GROUP)

    await chat.send(f"/start {code}")

    assert chat.telegram.calls == []
    assert await services.users.get_by_telegram_id(7) is None
