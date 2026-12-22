"""Handlers for people who have no account yet."""

from aiogram import Router
from aiogram.filters import CommandObject, CommandStart
from aiogram.types import CallbackQuery, Message
from aiogram.types import User as TelegramUser

from hroshyky.bot.keyboards import menu
from hroshyky.bot.utils.texts import TEXTS, Texts
from hroshyky.domains.services import Services
from hroshyky.domains.users.enums import Language


def create_router() -> Router:
    router = Router(name="registration")
    router.message.register(register, CommandStart())
    router.message.register(ask_to_start)
    router.callback_query.register(ask_to_start)
    return router


async def register(
    message: Message,
    command: CommandObject,
    event_from_user: TelegramUser,
    services: Services,
    t: Texts,
) -> None:
    if not command.args:
        await message.answer(t.invite_only)
        return
    user = await services.users.join_with_telegram(
        command.args,
        event_from_user.id,
        event_from_user.full_name,
        Language.from_code(event_from_user.language_code),
    )
    t = TEXTS[user.language]
    await message.answer(t.welcome, reply_markup=menu.main_menu(user, t))
    await message.answer(t.choose_language, reply_markup=menu.languages())


async def ask_to_start(event: Message | CallbackQuery, t: Texts) -> None:
    await event.answer(t.press_start)
