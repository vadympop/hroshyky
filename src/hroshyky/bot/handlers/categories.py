from aiogram import Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from hroshyky.bot.utils.filters import MenuButton
from hroshyky.bot.utils.formatting import category_name
from hroshyky.bot.utils.texts import Texts
from hroshyky.domains.services import Services
from hroshyky.domains.users.models import User


def create_router() -> Router:
    router = Router(name="categories")
    router.message.register(show_categories, Command("categories"))
    router.message.register(show_categories, MenuButton("menu_categories"))
    return router


async def show_categories(
    message: Message, state: FSMContext, services: Services, user: User, t: Texts
) -> None:
    await state.clear()
    lines = [t.categories, ""]
    for parent, children in await services.categories.get_tree(user.id):
        lines.append(category_name(parent, t))
        lines.extend(f"      {category_name(child, t)}" for child in children)
    await message.answer("\n".join(lines))
