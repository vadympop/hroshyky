from aiogram import Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from hroshyky.bot.filters import MenuButton
from hroshyky.bot.texts import Texts
from hroshyky.domains.categories.models import Category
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


def category_name(category: Category, t: Texts) -> str:
    if category.name is not None:
        return category.name
    return t.category_names[category.code] if category.code else ""
