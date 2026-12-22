from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.enums import ChatType
from aiogram.types import Chat, TelegramObject
from aiogram.types import User as TelegramUser
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hroshyky.bot.utils.texts import TEXTS
from hroshyky.domains.services import Services
from hroshyky.domains.users.enums import Language


class ContextMiddleware(BaseMiddleware):
    """Gives handlers `services`, `user` (or `None` before registration) and `t`, the texts."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        sender: TelegramUser | None = data.get("event_from_user")
        chat: Chat | None = data.get("event_chat")
        # Financial data must never show up in a group, so other chats get no answer at all.
        if sender is None or chat is None or chat.type != ChatType.PRIVATE:
            return None

        async with self._session_factory() as session:
            services = Services.from_session(session)
            user = await services.users.get_by_telegram_id(sender.id)
            language = user.language if user else Language.from_code(sender.language_code)
            data |= {"services": services, "user": user, "t": TEXTS[language]}
            return await handler(event, data)
