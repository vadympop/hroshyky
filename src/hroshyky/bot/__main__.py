"""Telegram bot, long polling. Run with `python -m hroshyky.bot`."""

import asyncio
import logging

from aiogram import Bot

from hroshyky.bot.dispatcher import create_dispatcher
from hroshyky.core.config import BotSettings
from hroshyky.core.database.engine import create_engine, create_session_factory
from hroshyky.core.log import setup_logging

logger = logging.getLogger("hroshyky.bot")


async def main() -> None:
    settings = BotSettings()
    setup_logging(settings.log_level)
    signup_code = settings.signup_code.get_secret_value()
    if not signup_code:
        logger.warning("SIGNUP_CODE is empty: anyone who finds the bot can create an account")

    engine = create_engine(settings)
    try:
        bot = Bot(settings.bot_token.get_secret_value())
        dispatcher = create_dispatcher(create_session_factory(engine), signup_code)
        await dispatcher.start_polling(bot)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
