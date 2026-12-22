import logging

from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.memory import SimpleEventIsolation
from aiogram.types import BotCommand
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hroshyky.bot.handlers import create_router
from hroshyky.bot.middlewares.context import ContextMiddleware
from hroshyky.bot.middlewares.errors import ErrorsMiddleware
from hroshyky.bot.utils.texts import EN, UK, Texts

logger = logging.getLogger(__name__)


def create_dispatcher(
    session_factory: async_sessionmaker[AsyncSession], storage: BaseStorage
) -> Dispatcher:
    """`storage` keeps unfinished dialogs."""
    # The isolation handles one update per user at a time, so a double tap cannot act twice.
    dispatcher = Dispatcher(storage=storage, events_isolation=SimpleEventIsolation())
    dispatcher.update.outer_middleware(ContextMiddleware(session_factory))
    dispatcher.message.middleware(ErrorsMiddleware())
    dispatcher.callback_query.middleware(ErrorsMiddleware())
    dispatcher.include_router(create_router())
    dispatcher.startup.register(set_commands)
    return dispatcher


async def set_commands(bot: Bot) -> None:
    try:
        await bot.set_my_commands(_commands(EN))
        await bot.set_my_commands(_commands(UK), language_code="uk")
    except TelegramAPIError as error:
        # The command list is only a hint in the chat, not a reason to stay offline.
        logger.warning("Could not set the command list: %s", error)


def _commands(t: Texts) -> list[BotCommand]:
    return [BotCommand(command=name, description=text) for name, text in t.commands.items()]
