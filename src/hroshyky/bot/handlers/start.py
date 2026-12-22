from aiogram import Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from hroshyky.bot.handlers.common import show
from hroshyky.bot.keyboards import menu
from hroshyky.bot.keyboards.common import CancelButton
from hroshyky.bot.utils.texts import Texts
from hroshyky.domains.services import Services
from hroshyky.domains.users.models import User


def create_router() -> Router:
    router = Router(name="start")
    router.message.register(start, CommandStart())
    router.message.register(cancel, Command("cancel"))
    router.callback_query.register(cancel_button, CancelButton.filter())
    return router


async def start(
    message: Message,
    command: CommandObject,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    await state.clear()
    # People who are in already may still open a link: the server's one makes them an owner.
    promoted = await services.users.become_owner(user, command.args) if command.args else False
    text = t.became_owner if promoted else t.welcome_back
    await message.answer(text, reply_markup=menu.main_menu(user, t))


async def cancel(message: Message, state: FSMContext, user: User, t: Texts) -> None:
    await state.clear()
    await message.answer(t.cancelled, reply_markup=menu.main_menu(user, t))


async def cancel_button(callback: CallbackQuery, state: FSMContext, t: Texts) -> None:
    await state.clear()
    await show(callback, t.cancelled)
