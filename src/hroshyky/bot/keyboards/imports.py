from collections.abc import Sequence
from enum import StrEnum

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from hroshyky.bot.keyboards.common import with_cancel
from hroshyky.bot.utils.formatting import wallet_title
from hroshyky.bot.utils.texts import Texts
from hroshyky.domains.wallets.models import Wallet


class ImportWallet(CallbackData, prefix="import_wallet"):
    # Which question it answers. Without it, a double tap would answer the next one too.
    step: int
    wallet_id: int


class ImportAction(StrEnum):
    RUN = "run"
    ASK_UNDO = "ask_undo"
    UNDO = "undo"


class ImportButton(CallbackData, prefix="import"):
    action: ImportAction


def wallets(wallets: Sequence[Wallet], step: int, t: Texts) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for wallet in wallets:
        builder.button(
            text=wallet_title(wallet), callback_data=ImportWallet(step=step, wallet_id=wallet.id)
        )
    return with_cancel(builder, t, *[1] * len(wallets))


def confirm(t: Texts) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=t.run_import, callback_data=ImportButton(action=ImportAction.RUN))
    return with_cancel(builder, t)


def undo(t: Texts) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=t.undo_import, callback_data=ImportButton(action=ImportAction.ASK_UNDO))
    return builder.as_markup()


def confirm_undo(t: Texts) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=t.delete, callback_data=ImportButton(action=ImportAction.UNDO))
    return with_cancel(builder, t)
