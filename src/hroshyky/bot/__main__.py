"""Telegram bot. Run with `python -m hroshyky.bot`.

It receives updates by webhook, or by long polling with `BOT_MODE=polling`.
"""

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiohttp import web

from hroshyky.bot.dispatcher import create_dispatcher
from hroshyky.bot.webhook import create_webhook_app
from hroshyky.core.config import BotSettings
from hroshyky.core.database.engine import create_engine, create_session_factory
from hroshyky.core.log import setup_logging
from hroshyky.core.shutdown import stop_on_signal

logger = logging.getLogger("hroshyky.bot")


async def run_polling(bot: Bot, dispatcher: Dispatcher) -> None:
    # Telegram refuses polling while a webhook is set. Waiting updates are kept.
    await bot.delete_webhook()
    await dispatcher.start_polling(bot)


async def run_webhook(bot: Bot, dispatcher: Dispatcher, settings: BotSettings) -> None:
    stop = stop_on_signal()
    app = create_webhook_app(bot, dispatcher, settings.webhook_url)
    runner = web.AppRunner(app, access_log=None)
    try:
        await runner.setup()
        await web.TCPSite(runner, settings.webhook_host, settings.webhook_port).start()
        await stop.wait()
    finally:
        # Requests that have already arrived are finished first.
        await runner.cleanup()


async def main() -> None:
    settings = BotSettings()
    setup_logging(settings.log_level)
    signup_code = settings.signup_code.get_secret_value()
    if not signup_code:
        logger.warning("SIGNUP_CODE is empty: anyone who finds the bot can create an account")

    engine = create_engine(settings)
    bot = Bot(settings.bot_token.get_secret_value())
    dispatcher = create_dispatcher(create_session_factory(engine), signup_code)
    try:
        if settings.bot_mode == "webhook":
            await run_webhook(bot, dispatcher, settings)
        else:
            await run_polling(bot, dispatcher)
    finally:
        await bot.session.close()
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
