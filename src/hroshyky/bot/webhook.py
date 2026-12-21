"""Receives updates over HTTP. Telegram needs a public HTTPS address, so a reverse proxy
in front of this server handles the certificate."""

import logging
import secrets
from collections.abc import AsyncIterator
from urllib.parse import urlsplit

from aiogram import Bot, Dispatcher
from aiogram.webhook.aiohttp_server import SimpleRequestHandler
from aiohttp import web

logger = logging.getLogger(__name__)


def create_webhook_app(bot: Bot, dispatcher: Dispatcher, url: str) -> web.Application:
    """Serve the path of `url` and tell Telegram to send updates there."""
    # Telegram repeats the secret in every request. A new one for each start is enough, because
    # each start also registers the webhook again.
    secret = secrets.token_urlsafe(32)
    # Telegram gets its answer after the handler, not before: an update that fails because the
    # database is down is then sent again instead of being lost.
    handler = SimpleRequestHandler(dispatcher, bot, handle_in_background=False, secret_token=secret)

    async def lifespan(_: web.Application) -> AsyncIterator[None]:
        await dispatcher.emit_startup(bot=bot, dispatcher=dispatcher, **dispatcher.workflow_data)
        await bot.set_webhook(
            url,
            secret_token=secret,
            allowed_updates=dispatcher.resolve_used_update_types(),
        )
        logger.info("Webhook is set to %s", url)
        yield
        # The webhook stays registered: Telegram keeps the updates until the bot is back.
        await dispatcher.emit_shutdown(bot=bot, dispatcher=dispatcher, **dispatcher.workflow_data)

    app = web.Application()
    app.router.add_post(urlsplit(url).path or "/", handler.handle)
    app.cleanup_ctx.append(lifespan)
    return app
