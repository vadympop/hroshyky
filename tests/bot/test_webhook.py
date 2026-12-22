from collections.abc import AsyncIterator
from typing import Any

import pytest
from aiogram import Bot, Dispatcher
from aiogram.methods import SendMessage, SetWebhook
from aiohttp.test_utils import TestClient, TestServer

from hroshyky.bot.utils.texts import EN
from hroshyky.bot.webhook import create_webhook_app
from tests.bot.chat import RecordingSession

UPDATE: dict[str, Any] = {
    "update_id": 1,
    "message": {
        "message_id": 1,
        "date": 0,
        "chat": {"id": 7, "type": "private"},
        "from": {"id": 7, "is_bot": False, "first_name": "Test", "language_code": "en"},
        "text": "hello",
    },
}


@pytest.fixture
def telegram() -> RecordingSession:
    return RecordingSession()


@pytest.fixture
async def client(
    dispatcher: Dispatcher, telegram: RecordingSession
) -> AsyncIterator[TestClient[Any, Any]]:
    bot = Bot("1:test", session=telegram)
    app = create_webhook_app(bot, dispatcher, "https://bot.example.com/telegram")
    async with TestClient(TestServer(app)) as client:
        yield client


def registration(telegram: RecordingSession) -> SetWebhook:
    [call] = [call for call in telegram.calls if isinstance(call, SetWebhook)]
    return call


async def send(client: TestClient[Any, Any], secret: str | None) -> int:
    headers = {"X-Telegram-Bot-Api-Secret-Token": secret} if secret else {}
    async with client.post("/telegram", json=UPDATE, headers=headers) as response:
        return response.status


async def test_start_registers_the_webhook(
    client: TestClient[Any, Any], telegram: RecordingSession
) -> None:
    call = registration(telegram)

    assert call.url == "https://bot.example.com/telegram"
    assert set(call.allowed_updates or []) == {"message", "callback_query"}
    assert not call.drop_pending_updates


async def test_update_is_answered(client: TestClient[Any, Any], telegram: RecordingSession) -> None:
    assert await send(client, registration(telegram).secret_token) == 200

    [answer] = [call for call in telegram.calls if isinstance(call, SendMessage)]
    assert answer.text == EN.press_start


@pytest.mark.parametrize("secret", [None, "wrong"])
async def test_requests_from_others_are_refused(
    client: TestClient[Any, Any], telegram: RecordingSession, secret: str | None
) -> None:
    assert await send(client, secret) == 401
    assert not any(isinstance(call, SendMessage) for call in telegram.calls)


async def test_update_is_sent_again_when_the_database_is_down(
    client: TestClient[Any, Any], telegram: RecordingSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fail(*_: object) -> None:
        raise OSError("database is down")

    monkeypatch.setattr("hroshyky.domains.users.service.UsersService.get_by_telegram_id", fail)

    # Telegram repeats an update until the answer is 2xx.
    assert await send(client, registration(telegram).secret_token) == 500
