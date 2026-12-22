from dataclasses import fields

from aiogram.filters import Filter
from aiogram.types import CallbackQuery, Message

from hroshyky.bot.utils.texts import TEXTS, Texts
from hroshyky.domains.bills.receipt import ReceiptCode
from hroshyky.domains.users.models import User


class IsRegistered(Filter):
    async def __call__(self, event: Message | CallbackQuery, user: User | None) -> bool:
        return user is not None


class MenuButton(Filter):
    """A tap on a menu button, in any language: the keyboard may be older than the setting."""

    def __init__(self, field: str) -> None:
        self._labels = {getattr(texts, field) for texts in TEXTS.values()}

    async def __call__(self, message: Message) -> bool:
        return message.text in self._labels


class HasReceiptCode(Filter):
    """A text with the code of a receipt, typed or copied from a scanner. Gives it as `code`."""

    async def __call__(self, message: Message) -> bool | dict[str, ReceiptCode]:
        code = ReceiptCode.find(message.text or "")
        return {"code": code} if code else False


class Answer(Filter):
    """Text typed as an answer to the bot's question.

    Commands and menu buttons are not answers, so they always leave a dialog.
    """

    _menu = frozenset(
        getattr(texts, field.name)
        for texts in TEXTS.values()
        for field in fields(Texts)
        if field.name.startswith("menu_")
    )

    async def __call__(self, message: Message) -> bool:
        text = message.text or ""
        return bool(text) and not text.startswith("/") and text not in self._menu
