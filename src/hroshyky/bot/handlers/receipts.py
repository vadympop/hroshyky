"""Adding an expense from the QR code of a receipt."""

import asyncio
from io import BytesIO

from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Document, Message, PhotoSize
from aiogram.utils.chat_action import ChatActionSender
from aiogram.utils.keyboard import InlineKeyboardBuilder

from hroshyky.bot.handlers.common import saved_transaction, show
from hroshyky.bot.keyboards import receipts as keyboards
from hroshyky.bot.keyboards.common import with_cancel
from hroshyky.bot.keyboards.receipts import LookupAction, LookupButton
from hroshyky.bot.utils.filters import Answer, HasReceiptCode
from hroshyky.bot.utils.formatting import parse_money
from hroshyky.bot.utils.texts import Texts
from hroshyky.domains.bills.enums import ScanStatus
from hroshyky.domains.bills.qr import find_receipt_code
from hroshyky.domains.bills.receipt import ReceiptCode
from hroshyky.domains.services import Services
from hroshyky.domains.users.models import User

# https://core.telegram.org/bots/api#getfile
MAX_FILE_SIZE = 20 * 1024 * 1024


class EnterTotal(StatesGroup):
    """The data has `lookup_id`."""

    total = State()


def create_router() -> Router:
    router = Router(name="receipts")
    message, callback = router.message, router.callback_query

    message.register(receive_photo, F.photo[-1].as_("photo"))
    message.register(receive_photo, F.document[F.mime_type.startswith("image/")].as_("photo"))
    message.register(receive_code, HasReceiptCode())
    callback.register(ask_total, LookupButton.filter(F.action == LookupAction.ENTER_TOTAL))
    callback.register(cancel, LookupButton.filter(F.action == LookupAction.CANCEL))
    message.register(type_total, StateFilter(EnterTotal.total), Answer())
    return router


async def receive_photo(
    message: Message,
    photo: PhotoSize | Document,
    bot: Bot,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    if (photo.file_size or 0) > MAX_FILE_SIZE:
        await message.answer(t.photo_too_large)
        return
    async with ChatActionSender.typing(message.chat.id, bot):
        content = BytesIO()
        await bot.download(photo, content)
        # The bot must keep answering other people in the meantime.
        code = await asyncio.to_thread(find_receipt_code, content.getvalue())
        if code is None:
            await message.answer(t.no_receipt_code)
            return
        await _scan(message, code, "", state, services, user, t)


async def receive_code(
    message: Message,
    code: ReceiptCode,
    bot: Bot,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    async with ChatActionSender.typing(message.chat.id, bot):
        # eKasa answers the same to a new receipt and to a typo.
        await _scan(message, code, t.check_typed_code, state, services, user, t)


async def _scan(
    message: Message,
    code: ReceiptCode,
    hint: str,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    await state.clear()
    scan = await services.bills.scan(user.id, code)
    title = {
        ScanStatus.SAVED: t.saved,
        ScanStatus.ALREADY_SAVED: t.receipt_already_saved,
        ScanStatus.NOT_FOUND: t.receipt_not_found,
        ScanStatus.UNAVAILABLE: t.receipt_unavailable,
    }[scan.status]
    if scan.transaction:
        await show(message, *await saved_transaction(title, scan.transaction, services, t))
    elif scan.lookup:
        if hint and scan.status is ScanStatus.NOT_FOUND:
            title = f"{title}\n\n{hint}"
        await show(message, title, keyboards.lookup(scan.lookup, t))


async def ask_total(
    callback: CallbackQuery, callback_data: LookupButton, state: FSMContext, t: Texts
) -> None:
    await state.set_state(EnterTotal.total)
    await state.set_data({"lookup_id": callback_data.lookup_id})
    await show(callback, t.ask_receipt_total, with_cancel(InlineKeyboardBuilder(), t))


async def type_total(
    message: Message, state: FSMContext, services: Services, user: User, t: Texts
) -> None:
    amount = parse_money(message.text or "")
    if amount is None:
        await message.answer(t.bad_amount)
        return
    data = await state.get_data()
    transaction = await services.bills.enter_total(user.id, data["lookup_id"], amount)
    await state.clear()
    await show(message, *await saved_transaction(t.saved, transaction, services, t))


async def cancel(
    callback: CallbackQuery,
    callback_data: LookupButton,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    await state.clear()
    await services.bills.cancel_lookup(user.id, callback_data.lookup_id)
    await show(callback, t.lookup_cancelled)
