import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramNetworkError
from aiogram.methods import GetMe, SetMyCommands

from hroshyky.bot.dispatcher import set_commands
from tests.bot.chat import RecordingSession


async def test_command_list_is_set_in_both_languages() -> None:
    telegram = RecordingSession()

    await set_commands(Bot("1:test", session=telegram))

    calls = [call for call in telegram.calls if isinstance(call, SetMyCommands)]
    assert [call.language_code for call in calls] == [None, "uk"]


async def test_bot_starts_without_the_command_list(caplog: pytest.LogCaptureFixture) -> None:
    telegram = RecordingSession()
    telegram.error = TelegramNetworkError(GetMe(), "unreachable")

    await set_commands(Bot("1:test", session=telegram))

    assert "Could not set the command list" in caplog.text
