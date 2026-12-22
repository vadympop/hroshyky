import re

import pytest
from aiogram import Dispatcher

from hroshyky.bot.utils.texts import EN
from hroshyky.domains.invitations.exceptions import (
    InvalidInvitationError,
    InvitationNotFoundError,
    OwnerOnlyError,
)
from hroshyky.domains.users.models import User
from tests.bot.chat import BOT_NAME, Chat


@pytest.fixture
def owner_chat(dispatcher: Dispatcher, owner: User) -> Chat:
    return Chat(dispatcher, telegram_id=1000)


async def create_link(owner_chat: Chat) -> str:
    """Create an invitation through the buttons and return its code."""
    await owner_chat.send(EN.menu_invitations)
    [text] = await owner_chat.tap(EN.create_invitation)
    match = re.search(rf"https://t\.me/{BOT_NAME}\?start=(\S+)", text)
    assert match is not None
    return match[1]


async def test_owner_invites_somebody(dispatcher: Dispatcher, owner_chat: Chat) -> None:
    assert await owner_chat.send(EN.menu_invitations) == [EN.invitations]
    assert owner_chat.labels == [EN.create_invitation]

    code = await create_link(owner_chat)
    assert owner_chat.labels == [EN.cancel_invitation, EN.back]
    await owner_chat.tap(EN.back)
    assert len(owner_chat.labels) == 2

    guest = Chat(dispatcher, telegram_id=8)
    assert await guest.send(f"/start {code}") == [EN.welcome, EN.choose_language]

    [text] = await owner_chat.send("/invitations")
    assert EN.joined in text
    assert "• Test, " in text
    assert owner_chat.labels == [EN.create_invitation]


async def test_link_can_be_shown_again(owner_chat: Chat) -> None:
    code = await create_link(owner_chat)
    await owner_chat.tap(EN.back)

    [text] = await owner_chat.tap("🔗")

    assert code in text


async def test_cancelled_link_lets_nobody_in(dispatcher: Dispatcher, owner_chat: Chat) -> None:
    code = await create_link(owner_chat)
    cancel = next(b.callback_data for b in owner_chat.buttons if b.text == EN.cancel_invitation)

    assert await owner_chat.tap(EN.cancel_invitation) == [EN.invitations]
    assert owner_chat.labels == [EN.create_invitation]

    guest = Chat(dispatcher, telegram_id=8)
    assert await guest.send(f"/start {code}") == [EN.errors[InvalidInvitationError]]
    # A second tap on the old button is answered too.
    assert await owner_chat.tap_data(cancel or "") == [EN.errors[InvitationNotFoundError]]


async def test_menu_button_is_only_for_owners(chat: Chat, owner_chat: Chat) -> None:
    await owner_chat.send("/start")

    assert EN.menu_invitations in owner_chat.menu
    assert EN.menu_invitations not in chat.menu


async def test_others_cannot_invite(chat: Chat, owner_chat: Chat) -> None:
    await create_link(owner_chat)
    cancel = next(b.callback_data for b in owner_chat.buttons if b.text == EN.cancel_invitation)
    refused = [EN.errors[OwnerOnlyError]]

    assert await chat.send("/invitations") == refused
    assert await chat.send(EN.menu_invitations) == refused
    for data in ("invitations:list", "invitations:create", cancel or ""):
        assert await chat.tap_data(data) == refused
