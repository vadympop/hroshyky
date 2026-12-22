from aiogram import Router

from hroshyky.bot.handlers import (
    categories,
    entry,
    fallback,
    imports,
    invitations,
    language,
    receipts,
    registration,
    start,
    summaries,
    transactions,
    transfers,
    wallets,
)
from hroshyky.bot.utils.filters import IsRegistered


def create_router() -> Router:
    """Order matters: the fallback answers whatever the others did not."""
    registered = Router(name="registered")
    registered.message.filter(IsRegistered())
    registered.callback_query.filter(IsRegistered())
    registered.include_routers(
        start.create_router(),
        # Before the dialogs: a receipt is never an answer to a question about something else.
        receipts.create_router(),
        language.create_router(),
        categories.create_router(),
        wallets.create_router(),
        invitations.create_router(),
        transactions.create_router(),
        transfers.create_router(),
        summaries.create_router(),
        imports.create_router(),
        entry.create_router(),
        fallback.create_router(),
    )

    router = Router(name="main")
    router.include_routers(registered, registration.create_router())
    return router
