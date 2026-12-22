from aiogram import Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from hroshyky.bot.keyboards import menu
from hroshyky.bot.utils.filters import MenuButton
from hroshyky.bot.utils.texts import TEXTS, Texts
from hroshyky.domains.services import Services
from hroshyky.domains.users.models import User


def create_router() -> Router:
    router = Router(name="language")
    router.message.register(choose, Command("language"))
    router.message.register(choose, MenuButton("menu_language"))
    router.callback_query.register(change, menu.LanguageChoice.filter())
    return router


async def choose(message: Message, state: FSMContext, t: Texts) -> None:
    await state.clear()
    await message.answer(t.choose_language, reply_markup=menu.languages())


async def change(
    callback: CallbackQuery, callback_data: menu.LanguageChoice, services: Services, user: User
) -> None:
    await services.users.set_language(user, callback_data.language)
    t = TEXTS[user.language]
    if isinstance(callback.message, Message):
        # A new message, not an edit: only that can replace the menu keyboard.
        await callback.message.answer(t.language_changed, reply_markup=menu.main_menu(user, t))
    await callback.answer()
