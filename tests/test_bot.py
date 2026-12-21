from collections.abc import AsyncGenerator
from datetime import UTC, datetime
from typing import Any

import pytest
from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.enums import ChatType
from aiogram.methods import SendMessage, TelegramMethod
from aiogram.types import Chat, Message, Update, User

from hroshyky.bot import texts
from hroshyky.bot.__main__ import create_dispatcher


class RecordingSession(BaseSession):
    """Keeps the calls the bot makes instead of sending them to Telegram."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[TelegramMethod[Any]] = []

    async def make_request(
        self, bot: Bot, method: TelegramMethod[Any], timeout: int | None = None
    ) -> Any:
        self.calls.append(method)
        return None

    async def stream_content(self, *args: Any, **kwargs: Any) -> AsyncGenerator[bytes]:
        raise NotImplementedError
        yield b""

    async def close(self) -> None:
        pass


async def send(text: str, *, language: str | None, chat_type: ChatType) -> list[Any]:
    session = RecordingSession()
    bot = Bot("1:test", session=session)
    message = Message(
        message_id=1,
        date=datetime.now(UTC),
        chat=Chat(id=7, type=chat_type),
        from_user=User(id=7, is_bot=False, first_name="Test", language_code=language),
        text=text,
    )
    await create_dispatcher().feed_update(bot, Update(update_id=1, message=message))
    return session.calls


@pytest.mark.parametrize(
    ("language", "expected"),
    [("uk", "uk"), ("en", "en"), ("en-GB", "en"), ("sk", "en"), (None, "en")],
)
async def test_start_greets_in_the_user_language(language: str | None, expected: str) -> None:
    calls = await send("/start", language=language, chat_type=ChatType.PRIVATE)

    assert len(calls) == 1
    assert isinstance(calls[0], SendMessage)
    assert calls[0].chat_id == 7
    assert calls[0].text == texts.START[expected]


async def test_bot_stays_silent_in_groups() -> None:
    assert await send("/start", language="uk", chat_type=ChatType.GROUP) == []
