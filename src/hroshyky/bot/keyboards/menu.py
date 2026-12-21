from aiogram.filters.callback_data import CallbackData
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from hroshyky.bot.texts import Texts
from hroshyky.domains.users.enums import Language


class LanguageChoice(CallbackData, prefix="language"):
    language: Language


def main_menu(t: Texts) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=t.menu_wallets), KeyboardButton(text=t.menu_categories)],
            [KeyboardButton(text=t.menu_language)],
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
