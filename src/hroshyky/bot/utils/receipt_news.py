"""Tells people about the receipts that the worker has found, or has stopped looking for."""

import asyncio
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hroshyky.bot.handlers.common import saved_transaction
from hroshyky.bot.utils.consts import RECEIPT_NEWS_INTERVAL_SECONDS
from hroshyky.bot.utils.formatting import format_date
from hroshyky.bot.utils.texts import TEXTS
from hroshyky.domains.bills.models import ReceiptLookup
from hroshyky.domains.services import Services

logger = logging.getLogger(__name__)


async def tell_news_forever(
    bot: Bot,
    session_factory: async_sessionmaker[AsyncSession],
    interval: float = RECEIPT_NEWS_INTERVAL_SECONDS,
) -> None:
    while True:
        try:
            async with session_factory() as session:
                await tell_news(bot, Services.from_session(session))
        except Exception as error:
            # The database or Telegram is down. The news waits in the database.
            logger.warning("Could not tell about receipts, retrying in %s s: %r", interval, error)
        await asyncio.sleep(interval)


async def tell_news(bot: Bot, services: Services) -> None:
    for lookup in await services.bills.list_finished_lookups():
        try:
            await _tell(bot, services, lookup)
        except (TelegramForbiddenError, TelegramBadRequest) as error:
            # The user has blocked the bot. The expense is in the history anyway.
            logger.warning("Could not tell about a receipt: %s", error)
        await services.bills.forget_lookup(lookup)


async def _tell(bot: Bot, services: Services, lookup: ReceiptLookup) -> None:
    account = await services.users.get_with_telegram_id(lookup.user_id)
    if account is None:
        return
    user, telegram_id = account
    t = TEXTS[user.language]
    transaction = lookup.transaction
    if transaction and transaction.bill:
        text, markup = await saved_transaction(t.receipt_found_later, transaction, services, t)
        await bot.send_message(telegram_id, text, reply_markup=markup)
    else:
        text = t.receipt_never_found.format(date=format_date(lookup.created_at.date()))
        await bot.send_message(telegram_id, text)
