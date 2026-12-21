import logging
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.types import CallbackQuery, Message, TelegramObject

from hroshyky.bot.texts import Texts
from hroshyky.core.exceptions import DomainError

logger = logging.getLogger(__name__)


class ErrorsMiddleware(BaseMiddleware):
    """Answers with a readable message when a handler fails, so a button never just hangs."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        t: Texts = data["t"]
        try:
            return await handler(event, data)
        except DomainError as error:
            await self._answer(event, t.errors.get(type(error), t.unexpected_error))
        except TelegramBadRequest as error:
            # A second tap on the same button asks for the text that is already there.
            if "message is not modified" not in error.message:
                raise
            if isinstance(event, CallbackQuery):
                await event.answer()
        except TelegramAPIError:
            # Telegram itself failed, so another message would fail too.
            raise
        except Exception:
            logger.exception("Handler failed")
            await self._answer(event, t.unexpected_error)
        return None

    @staticmethod
    async def _answer(event: TelegramObject, text: str) -> None:
        if isinstance(event, CallbackQuery):
            await event.answer(text, show_alert=True)
        elif isinstance(event, Message):
            await event.answer(text)
