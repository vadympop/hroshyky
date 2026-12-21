from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from hroshyky.bot.keyboards import menu
from hroshyky.bot.texts import Texts


def create_router() -> Router:
    router = Router(name="start")
    router.message.register(start, CommandStart())
    router.message.register(cancel, Command("cancel"))
    return router


async def start(message: Message, state: FSMContext, t: Texts) -> None:
    await state.clear()
    await message.answer(t.welcome_back, reply_markup=menu.main_menu(t))


async def cancel(message: Message, state: FSMContext, t: Texts) -> None:
    await state.clear()
    await message.answer(t.cancelled, reply_markup=menu.main_menu(t))
