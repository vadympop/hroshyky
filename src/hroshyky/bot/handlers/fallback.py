from aiogram import Router
from aiogram.types import CallbackQuery, Message

from hroshyky.bot.keyboards import menu
from hroshyky.bot.utils.texts import Texts
from hroshyky.domains.users.models import User


def create_router() -> Router:
    router = Router(name="fallback")
    router.message.register(unknown_message)
    router.callback_query.register(outdated_button)
    return router


async def unknown_message(message: Message, user: User, t: Texts) -> None:
    await message.answer(t.not_understood, reply_markup=menu.main_menu(user, t))


async def outdated_button(callback: CallbackQuery, t: Texts) -> None:
    await callback.answer(t.outdated_button, show_alert=True)
