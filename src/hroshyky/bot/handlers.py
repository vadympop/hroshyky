from aiogram import F, Router
from aiogram.enums import ChatType
from aiogram.filters import CommandStart
from aiogram.types import Message

from hroshyky.bot import texts


def create_router() -> Router:
    router = Router(name="main")
    # Financial data must never show up in a group, so the bot answers in private chats only.
    router.message.filter(F.chat.type == ChatType.PRIVATE)
    router.message.register(start, CommandStart())
    return router


async def start(message: Message) -> None:
    language_code = message.from_user.language_code if message.from_user else None
    await message.answer(texts.pick(texts.START, language_code))
