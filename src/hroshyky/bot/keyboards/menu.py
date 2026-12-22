from aiogram.filters.callback_data import CallbackData
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from hroshyky.bot.utils.texts import Texts
from hroshyky.domains.users.enums import Language
from hroshyky.domains.users.models import User


class LanguageChoice(CallbackData, prefix="language"):
    language: Language


def main_menu(user: User, t: Texts) -> ReplyKeyboardMarkup:
    owner_row = [KeyboardButton(text=t.menu_invitations)] if user.is_owner else []
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=t.menu_expense), KeyboardButton(text=t.menu_income)],
            [KeyboardButton(text=t.menu_transfer), KeyboardButton(text=t.menu_history)],
            [KeyboardButton(text=t.menu_summary), KeyboardButton(text=t.menu_wallets)],
            [KeyboardButton(text=t.menu_categories), KeyboardButton(text=t.menu_language)],
            *([owner_row] if owner_row else []),
        ],
        resize_keyboard=True,
        is_persistent=True,
    )


def languages() -> InlineKeyboardMarkup:
    names = {Language.UK: "Українська", Language.EN: "English"}
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=name, callback_data=LanguageChoice(language=language).pack()
                )
                for language, name in names.items()
            ]
        ]
    )
