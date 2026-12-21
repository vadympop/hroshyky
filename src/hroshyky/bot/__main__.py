"""Telegram bot, long polling. Run with `python -m hroshyky.bot`."""

import asyncio

from aiogram import Bot

from hroshyky.bot.dispatcher import create_dispatcher
from hroshyky.core.config import BotSettings
from hroshyky.core.database.engine import create_engine, create_session_factory
from hroshyky.core.log import setup_logging


async def main() -> None:
    settings = BotSettings()
    setup_logging(settings.log_level)
    engine = create_engine(settings)
    try:
        bot = Bot(settings.bot_token.get_secret_value())
        dispatcher = create_dispatcher(create_session_factory(engine))
        await dispatcher.start_polling(bot)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
