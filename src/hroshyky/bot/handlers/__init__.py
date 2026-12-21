from aiogram import Router

from hroshyky.bot.filters import IsRegistered
from hroshyky.bot.handlers import (
    categories,
    fallback,
    invitations,
    language,
    registration,
    start,
    wallets,
)


def create_router() -> Router:
    """Order matters: menu buttons come before dialogs, so they always leave a dialog."""
    registered = Router(name="registered")
    registered.message.filter(IsRegistered())
    registered.callback_query.filter(IsRegistered())
    registered.include_routers(
        start.create_router(),
        language.create_router(),
        categories.create_router(),
        wallets.create_router(),
        invitations.create_router(),
        fallback.create_router(),
    )

    router = Router(name="main")
    router.include_routers(registered, registration.create_router())
    return router
