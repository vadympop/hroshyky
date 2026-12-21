"""Telegram bot, long polling. Run with `python -m hroshyky.bot`."""

import asyncio

from aiogram import Bot, Dispatcher

from hroshyky.bot.handlers import create_router
from hroshyky.core.config import BotSettings
from hroshyky.core.log import setup_logging


def create_dispatcher() -> Dispatcher:
    dispatcher = Dispatcher()
    dispatcher.include_router(create_router())
    return dispatcher


async def main() -> None:
    settings = BotSettings()
    setup_logging(settings.log_level)
    bot = Bot(settings.bot_token.get_secret_value())
    await create_dispatcher().start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
