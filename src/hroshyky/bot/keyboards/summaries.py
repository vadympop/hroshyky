import datetime

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from hroshyky.bot.utils.summary_report import month_title
from hroshyky.bot.utils.texts import Texts
from hroshyky.domains.summaries.service import Summary


class SummaryMonth(CallbackData, prefix="summary"):
    # Any day of the month.
    ordinal: int


def months(summary: Summary, t: Texts) -> InlineKeyboardMarkup:
    """Buttons for the neighbouring months, if there is something to see."""
    builder = InlineKeyboardBuilder()
    if summary.has_older:
        older = summary.previous.first
        builder.button(
            text=f"« {month_title(older, t)}", callback_data=SummaryMonth(ordinal=older.toordinal())
        )
    if summary.has_newer:
        newer = summary.period.last + datetime.timedelta(days=1)
        builder.button(
            text=f"{month_title(newer, t)} »", callback_data=SummaryMonth(ordinal=newer.toordinal())
        )
    return InlineKeyboardMarkup(inline_keyboard=builder.export())
