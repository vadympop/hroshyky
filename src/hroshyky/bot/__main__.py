"""Telegram bot. Run with `python -m hroshyky.bot`.

It receives updates by webhook, or by long polling with `BOT_MODE=polling`.
"""

import asyncio

from aiogram import Bot, Dispatcher
from aiohttp import web

from hroshyky.bot.dispatcher import create_dispatcher
from hroshyky.bot.utils.receipt_news import tell_news_forever
from hroshyky.bot.utils.storage import create_storage
from hroshyky.bot.webhook import create_webhook_app
from hroshyky.core.config import BotSettings
from hroshyky.core.database.engine import create_engine, create_session_factory
from hroshyky.core.log import setup_logging
from hroshyky.core.shutdown import stop_on_signal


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

    engine = create_engine(settings)
    bot = Bot(settings.bot_token.get_secret_value())
    storage = create_storage(settings.redis_url.get_secret_value())
    session_factory = create_session_factory(engine)
    dispatcher = create_dispatcher(session_factory, storage)
    news = asyncio.create_task(tell_news_forever(bot, session_factory))
    try:
        if settings.bot_mode == "webhook":
            await run_webhook(bot, dispatcher, settings)
        else:
            await run_polling(bot, dispatcher)
    finally:
        news.cancel()
        await asyncio.gather(news, return_exceptions=True)
        await storage.close()
        await bot.session.close()
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
