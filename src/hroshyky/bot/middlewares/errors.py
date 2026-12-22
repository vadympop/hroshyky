import logging
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.types import CallbackQuery, Message, TelegramObject

from hroshyky.bot.utils.texts import Texts
from hroshyky.core.exceptions import DomainError

logger = logging.getLogger(__name__)


class ErrorsMiddleware(BaseMiddleware):
    """Answers with a readable message when a handler fails, so a button never just hangs.

    Nothing is raised further: Telegram would send the same update again, and the handler may
    have saved its change already.
    """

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
            if "message is not modified" in error.message:
                await self._answer(event, None)
            else:
                logger.exception("Telegram refused a request")
        except TelegramAPIError as error:
            # Telegram is unreachable or the user blocked the bot, so an answer would fail too.
            logger.warning("Could not answer: %s", error)
        except Exception:
            logger.exception("Handler failed")
            await self._answer(event, t.unexpected_error)
        return None

    @staticmethod
    async def _answer(event: TelegramObject, text: str | None) -> None:
        try:
            if isinstance(event, CallbackQuery):
                await event.answer(text, show_alert=text is not None)
            elif isinstance(event, Message) and text is not None:
                await event.answer(text)
        except TelegramAPIError as error:
            logger.warning("Could not answer: %s", error)
