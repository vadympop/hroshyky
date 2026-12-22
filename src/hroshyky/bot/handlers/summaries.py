"""How much was spent in a month, and on what."""

import datetime

from aiogram import Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from hroshyky.bot.handlers.common import show
from hroshyky.bot.keyboards import summaries as keyboards
from hroshyky.bot.keyboards.summaries import SummaryMonth
from hroshyky.bot.utils.filters import MenuButton
from hroshyky.bot.utils.summary_report import summary_report
from hroshyky.bot.utils.texts import Texts
from hroshyky.domains.services import Services
from hroshyky.domains.transactions.service import today
from hroshyky.domains.users.models import User


def create_router() -> Router:
    router = Router(name="summaries")
    router.message.register(show_current, Command("summary"))
    router.message.register(show_current, MenuButton("menu_summary"))
    router.callback_query.register(show_month, SummaryMonth.filter())
    return router


async def show_current(
    message: Message, state: FSMContext, services: Services, user: User, t: Texts
) -> None:
    await state.clear()
    await _show(message, today(), services, user, t)


async def show_month(
    callback: CallbackQuery, callback_data: SummaryMonth, services: Services, user: User, t: Texts
) -> None:
    day = datetime.date.fromordinal(callback_data.ordinal)
    await _show(callback, day, services, user, t)


async def _show(
    event: Message | CallbackQuery, day: datetime.date, services: Services, user: User, t: Texts
) -> None:
    summary = await services.summaries.month(user.id, day)
    await show(event, summary_report(summary, t), keyboards.months(summary, t))
