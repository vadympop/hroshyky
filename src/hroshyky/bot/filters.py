from aiogram.filters import Filter
from aiogram.types import CallbackQuery, Message

from hroshyky.bot.texts import TEXTS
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
