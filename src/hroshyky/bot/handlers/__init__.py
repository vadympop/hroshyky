from aiogram import Router

from hroshyky.bot.filters import IsRegistered
from hroshyky.bot.handlers import fallback, language, registration, start


def create_router() -> Router:
    """People without an account only ever reach the registration handlers."""
    registered = Router(name="registered")
    registered.message.filter(IsRegistered())
    registered.callback_query.filter(IsRegistered())
    registered.include_routers(
        start.create_router(),
        language.create_router(),
        fallback.create_router(),
    )

    router = Router(name="main")
    router.include_routers(registered, registration.create_router())
    return router
