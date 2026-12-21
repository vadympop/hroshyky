"""Settings read from environment variables, or from `.env` during local development."""

import re
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    """Settings every service needs."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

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

    @field_validator("signup_code")
    @classmethod
    def _fits_a_telegram_link(cls, value: SecretStr) -> SecretStr:
        if re.fullmatch(r"[A-Za-z0-9_-]{0,64}", value.get_secret_value()) is None:
            raise ValueError("Use up to 64 letters, digits, _ and -")
        return value
