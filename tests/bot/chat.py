"""A person chatting with the bot, with Telegram replaced by a recorder."""

from collections.abc import AsyncGenerator
from datetime import UTC, datetime
from typing import Any

from aiogram import Bot, Dispatcher
from aiogram.client.session.base import BaseSession
from aiogram.enums import ChatType
from aiogram.methods import (
    AnswerCallbackQuery,
    EditMessageText,
    GetFile,
    GetMe,
    SendMessage,
    TelegramMethod,
)
from aiogram.types import (
    CallbackQuery,
    Document,
    File,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    PhotoSize,
    ReplyKeyboardMarkup,
    Update,
    User,
)
from aiogram.types import Chat as TelegramChat

from hroshyky.bot.utils.texts import EN

BOT_NAME = "hroshyky_test_bot"


class RecordingSession(BaseSession):
    """Keeps the calls the bot makes instead of sending them to Telegram."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[TelegramMethod[Any]] = []
        self.error: Exception | None = None
        # The content of sent files by ID.
        self.files: dict[str, bytes] = {}

    async def make_request(
        self, bot: Bot, method: TelegramMethod[Any], timeout: int | None = None
    ) -> Any:
        self.calls.append(method)
        if self.error and not isinstance(method, AnswerCallbackQuery):
            raise self.error
        if isinstance(method, GetMe):
            return User(id=1, is_bot=True, first_name="hroshyky", username=BOT_NAME)
        if isinstance(method, GetFile):
            return File(file_id=method.file_id, file_unique_id="1", file_path=method.file_id)
        return None

    async def stream_content(self, url: str, *args: Any, **kwargs: Any) -> AsyncGenerator[bytes]:
        yield self.files[url.rsplit("/", 1)[-1]]

    async def close(self) -> None:
        pass


class Chat:
    def __init__(
        self,
        dispatcher: Dispatcher,
        telegram_id: int = 7,
        language: str | None = "en",
        type: ChatType = ChatType.PRIVATE,
    ) -> None:
        self.telegram = RecordingSession()
        self.bot = Bot("1:test", session=self.telegram)
        self._dispatcher = dispatcher
        self._chat = TelegramChat(id=telegram_id, type=type)
        self._person = User(id=telegram_id, is_bot=False, first_name="Test", language_code=language)
        self.buttons: list[InlineKeyboardButton] = []

    async def send(self, text: str | None) -> list[str]:
        """Send a message and return the texts the bot answers with."""
        return await self._feed(Update(update_id=1, message=self._message(text, self._person)))

    async def send_file(
        self, name: str, content: bytes, size: int | None = None, type: str | None = None
    ) -> list[str]:
        """Send a file. `size` is what Telegram says about it, if not the truth."""
        file_id = f"file{len(self.telegram.files)}"
        self.telegram.files[file_id] = content
        document = Document(
            file_id=file_id,
            file_unique_id=file_id,
            file_name=name,
            mime_type=type,
            file_size=len(content) if size is None else size,
        )
        message = self._message(None, self._person).model_copy(update={"document": document})
        return await self._feed(Update(update_id=1, message=message))

    async def send_photo(self, content: bytes) -> list[str]:
        """Send a photo. Telegram offers it in two sizes, and only the larger one is good."""
        small, large = (
            PhotoSize(file_id=name, file_unique_id=name, width=side, height=side)
            for name, side in (("small", 90), ("large", 1280))
        )
        self.telegram.files |= {"small": b"", "large": content}
        message = self._message(None, self._person).model_copy(update={"photo": [small, large]})
        return await self._feed(Update(update_id=1, message=message))

    async def tap(self, label: str) -> list[str]:
        """Tap a button under the bot's last message that has buttons."""
        data = next(b.callback_data for b in self.buttons if (b.text or "").startswith(label))
        return await self.tap_data(data or "")

    async def tap_data(self, data: str) -> list[str]:
        callback = CallbackQuery(
            id="1",
            from_user=self._person,
            chat_instance="1",
            message=self._message("…", None),
            data=data,
        )
        return await self._feed(Update(update_id=1, callback_query=callback))

    @property
    def labels(self) -> list[str]:
        return [button.text or "" for button in self.buttons]

    @property
    def menu(self) -> list[str]:
        """The newest menu keyboard the bot has sent."""
        for call in reversed(self.telegram.calls):
            if isinstance(call, SendMessage) and isinstance(call.reply_markup, ReplyKeyboardMarkup):
                return [button.text for row in call.reply_markup.keyboard for button in row]
        return []

    def _message(self, text: str | None, sender: User | None) -> Message:
        return Message(
            message_id=1, date=datetime.now(UTC), chat=self._chat, from_user=sender, text=text
        )

    async def _feed(self, update: Update) -> list[str]:
        before = len(self.telegram.calls)
        await self._dispatcher.feed_update(self.bot, update)
        texts = []
        for call in self.telegram.calls[before:]:
            if isinstance(call, SendMessage | EditMessageText):
                if isinstance(call.reply_markup, InlineKeyboardMarkup):
                    self.buttons = [b for row in call.reply_markup.inline_keyboard for b in row]
                texts.append(call.text or "")
            elif isinstance(call, AnswerCallbackQuery) and call.text:
                texts.append(call.text)
        return texts


async def add_wallet(
    chat: Chat, name: str, balance: str = "10", icon: str = "💳", currency: str = "EUR"
) -> list[str]:
    await chat.send("/wallets")
    await chat.tap(EN.add_wallet)
    await chat.send(name)
    await chat.tap(icon)
    await chat.tap(currency)
    return await chat.send(balance)


def plain(text: str) -> str:
    """With ordinary spaces in amounts."""
    return text.replace("\N{NO-BREAK SPACE}", " ")
