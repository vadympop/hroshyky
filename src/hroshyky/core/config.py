"""Settings read from environment variables, or from `.env` during local development."""

import re
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

# https://core.telegram.org/bots/api#setwebhook
TELEGRAM_PORTS = (443, 80, 88, 8443)


class Settings(BaseSettings):
    """Settings every service needs."""

    # Validation errors end up in the log, so they must not quote the secrets.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "hroshyky"
    db_user: str = "hroshyky"
    db_password: SecretStr = Field(min_length=1)

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+asyncpg",
            username=self.db_user,
            password=self.db_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        )


class BotSettings(Settings):
    """Only the bot gets the Telegram token, so the other services run without it."""

    bot_token: SecretStr = Field(min_length=1)
    # When set, new users can only join with t.me/<bot>?start=<code>.
    signup_code: SecretStr = SecretStr("")

    bot_mode: Literal["webhook", "polling"] = "webhook"
    # The public address of the bot. Its path must reach the bot unchanged.
    webhook_url: str = ""
    webhook_host: str = "127.0.0.1"
    webhook_port: int = 8080

    @field_validator("signup_code")
    @classmethod
    def _fits_a_telegram_link(cls, value: SecretStr) -> SecretStr:
        if re.fullmatch(r"[A-Za-z0-9_-]{0,64}", value.get_secret_value()) is None:
            raise ValueError("Use up to 64 letters, digits, _ and -")
        return value

    @model_validator(mode="after")
    def _webhook_has_an_address(self) -> Self:
        if self.bot_mode == "webhook":
            url = urlsplit(self.webhook_url)
            if url.scheme != "https" or not url.hostname:
                raise ValueError(
                    "Set WEBHOOK_URL to a public https:// address, or BOT_MODE=polling"
                )
            if url.port not in (None, *TELEGRAM_PORTS):
                raise ValueError(f"Telegram only sends webhooks to ports {TELEGRAM_PORTS}")
        return self
