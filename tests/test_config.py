import pytest
from pydantic import ValidationError

from hroshyky.core.config import BotSettings, Settings


def test_database_url_escapes_special_characters() -> None:
    settings = Settings(db_password="p@ss/word", db_host="db")

    assert settings.database_url.render_as_string(hide_password=False) == (
        "postgresql+asyncpg://hroshyky:p%40ss%2Fword@db:5432/hroshyky"
    )


def test_secrets_are_hidden_when_printed() -> None:
    settings = BotSettings(db_password="db-secret", bot_token="bot-secret", bot_mode="polling")

    assert "db-secret" not in repr(settings)
    assert "bot-secret" not in repr(settings)
    assert "db-secret" not in str(settings.database_url)


@pytest.mark.parametrize("token", [None, ""])
def test_bot_refuses_to_start_without_a_token(
    monkeypatch: pytest.MonkeyPatch, token: str | None
) -> None:
    if token is None:
        monkeypatch.delenv("BOT_TOKEN", raising=False)
    else:
        monkeypatch.setenv("BOT_TOKEN", token)

    with pytest.raises(ValidationError, match="bot_token"):
        BotSettings(_env_file=None, db_password="x")


@pytest.mark.parametrize("code", ["with space", "код", "x" * 65])
def test_signup_code_must_fit_a_telegram_link(code: str) -> None:
    with pytest.raises(ValidationError, match="signup_code"):
        BotSettings(_env_file=None, db_password="x", bot_token="x", signup_code=code)


@pytest.mark.parametrize(
    "url",
    ["", "http://bot.example.com/telegram", "bot.example.com", "https://bot.example.com:8080/"],
)
def test_webhook_needs_an_address_telegram_accepts(url: str) -> None:
    with pytest.raises(ValidationError, match=r"WEBHOOK_URL|ports"):
        BotSettings(_env_file=None, db_password="x", bot_token="x", webhook_url=url)


def test_polling_needs_no_address() -> None:
    settings = BotSettings(_env_file=None, db_password="x", bot_token="x", bot_mode="polling")

    assert settings.webhook_url == ""


def test_errors_do_not_reveal_secrets() -> None:
    with pytest.raises(ValidationError) as error:
        BotSettings(_env_file=None, db_password="db-secret", bot_token="bot-secret")

    assert "secret" not in str(error.value)
