import pytest
from pydantic import ValidationError

from hroshyky.core.config import BotSettings, Settings


def test_database_url_escapes_special_characters() -> None:
    settings = Settings(db_password="p@ss/word", db_host="db")

    assert settings.database_url.render_as_string(hide_password=False) == (
        "postgresql+asyncpg://hroshyky:p%40ss%2Fword@db:5432/hroshyky"
    )


def test_secrets_are_hidden_when_printed() -> None:
    settings = BotSettings(db_password="db-secret", bot_token="bot-secret")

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
