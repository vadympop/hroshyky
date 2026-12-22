from enum import StrEnum

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from hroshyky.bot.utils.texts import Texts
from hroshyky.domains.bills.models import ReceiptLookup


class LookupAction(StrEnum):
    ENTER_TOTAL = "total"
    CANCEL = "cancel"


class LookupButton(CallbackData, prefix="receipt"):
    action: LookupAction
    lookup_id: int


def lookup(lookup: ReceiptLookup, t: Texts) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for text, action in (
        (t.enter_total, LookupAction.ENTER_TOTAL),
        (t.cancel_lookup, LookupAction.CANCEL),
    ):
        builder.button(text=text, callback_data=LookupButton(action=action, lookup_id=lookup.id))
    return InlineKeyboardMarkup(inline_keyboard=builder.adjust(1).export())
