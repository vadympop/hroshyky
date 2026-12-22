from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from hroshyky.bot.utils.texts import Texts


class CancelButton(CallbackData, prefix="cancel"):
    """Leaves the current dialog, whichever it is."""


def with_cancel(builder: InlineKeyboardBuilder, t: Texts, *sizes: int) -> InlineKeyboardMarkup:
    """Rows of the given sizes, then a cancel button."""
    builder.button(text=t.cancel, callback_data=CancelButton())
    return InlineKeyboardMarkup(inline_keyboard=builder.adjust(*sizes, 1).export())
