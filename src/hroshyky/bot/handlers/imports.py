"""Importing the spreadsheet of past expenses: the file, a wallet for each name in it, a check."""

import asyncio
from io import BytesIO

from aiogram import Bot, F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from hroshyky.bot.handlers.common import show
from hroshyky.bot.keyboards import imports as keyboards
from hroshyky.bot.keyboards import wallets as wallet_keyboards
from hroshyky.bot.keyboards.imports import ImportAction, ImportButton, ImportWallet
from hroshyky.bot.utils import import_report
from hroshyky.bot.utils.formatting import wallet_title
from hroshyky.bot.utils.texts import Texts
from hroshyky.domains.imports.consts import MAX_FILE_SIZE
from hroshyky.domains.imports.exceptions import UnreadableFileError
from hroshyky.domains.imports.workbook import Workbook, read_workbook
from hroshyky.domains.services import Services
from hroshyky.domains.users.models import User


class ExcelImport(StatesGroup):
    """The data has `file_id`, `questions` and `wallet_ids`.

    The questions are texts by the name of a wallet in the file. An empty name stands for the rows
    without one. `wallet_ids` are the answers so far, in the same order.
    """

    wallets = State()
    confirmation = State()


def create_router() -> Router:
    router = Router(name="imports")
    message, callback = router.message, router.callback_query

    message.register(ask_file, Command("import"))
    message.register(receive_file, F.document.file_name.lower().endswith(".xlsx"))
    callback.register(set_wallet, StateFilter(ExcelImport.wallets), ImportWallet.filter())
    callback.register(
        run,
        StateFilter(ExcelImport.confirmation),
        ImportButton.filter(F.action == ImportAction.RUN),
    )
    callback.register(ask_undo, ImportButton.filter(F.action == ImportAction.ASK_UNDO))
    callback.register(undo, ImportButton.filter(F.action == ImportAction.UNDO))
    return router


async def ask_file(
    message: Message, state: FSMContext, services: Services, user: User, t: Texts
) -> None:
    await state.clear()
    imported = await services.imports.is_started(user.id)
    await show(message, t.ask_import_file, keyboards.undo(t) if imported else None)


async def receive_file(
    message: Message, bot: Bot, state: FSMContext, services: Services, user: User, t: Texts
) -> None:
    await state.clear()
    document = message.document
    if document is None or (document.file_size or 0) > MAX_FILE_SIZE:
        raise UnreadableFileError
    book = await _download(bot, document.file_id)
    new = await services.imports.without_imported(user.id, book)
    if not new.months:
        await show(message, t.nothing_to_import, keyboards.undo(t))
        return
    wallets = await services.wallets.list_active(user.id)
    if not wallets:
        archived = await services.wallets.list_archived(user.id)
        markup = wallet_keyboards.active_wallets([], {}, len(archived), t)
        await show(message, t.no_wallets, markup)
        return

    left_out = _count(book) - _count(new)
    await message.answer(import_report.summary(new, left_out, t))
    for text in import_report.review(new.review, t):
        await message.answer(text)
    names = {record.wallet or "" for month in new.months for record in month.records}
    questions = {name: import_report.question(name, new, t) for name in sorted(names)}
    await state.set_state(ExcelImport.wallets)
    await state.set_data({"file_id": document.file_id, "questions": questions, "wallet_ids": []})
    await show(message, next(iter(questions.values())), keyboards.wallets(wallets, 0, t))


async def set_wallet(
    callback: CallbackQuery,
    callback_data: ImportWallet,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    data = await state.get_data()
    questions: dict[str, str] = data["questions"]
    wallet_ids: list[int] = data["wallet_ids"]
    if callback_data.step != len(wallet_ids):
        await callback.answer()
        return
    wallet = await services.wallets.get(user.id, callback_data.wallet_id)
    wallet_ids = [*wallet_ids, wallet.id]
    await state.update_data(wallet_ids=wallet_ids)
    if len(wallet_ids) < len(questions):
        wallets = await services.wallets.list_active(user.id)
        question = list(questions.values())[len(wallet_ids)]
        await show(callback, question, keyboards.wallets(wallets, len(wallet_ids), t))
        return

    await state.set_state(ExcelImport.confirmation)
    chosen = [
        f"{name or t.import_no_name} → {wallet_title(await services.wallets.get(user.id, id_))}"
        for name, id_ in zip(questions, wallet_ids, strict=True)
    ]
    text = t.confirm_import.format(wallets="\n".join(chosen))
    await show(callback, text, keyboards.confirm(t))


async def run(
    callback: CallbackQuery, bot: Bot, state: FSMContext, services: Services, user: User, t: Texts
) -> None:
    data = await state.get_data()
    book = await _download(bot, data["file_id"])
    wallet_ids = {
        name or None: wallet_id
        for name, wallet_id in zip(data["questions"], data["wallet_ids"], strict=True)
    }
    count = await services.imports.run(user.id, book, wallet_ids)
    await state.clear()
    await show(callback, t.imported.format(count=count), keyboards.undo(t))


async def ask_undo(callback: CallbackQuery, state: FSMContext, t: Texts) -> None:
    await state.clear()
    await show(callback, t.ask_undo_import, keyboards.confirm_undo(t))


async def undo(
    callback: CallbackQuery, state: FSMContext, services: Services, user: User, t: Texts
) -> None:
    await state.clear()
    count = await services.imports.undo(user.id)
    await show(callback, t.import_undone.format(count=count))


async def _download(bot: Bot, file_id: str) -> Workbook:
    content = BytesIO()
    await bot.download(file_id, content)
    # Reading takes a second or so, and the bot must keep answering other people.
    return await asyncio.to_thread(read_workbook, content.getvalue())


def _count(book: Workbook) -> int:
    return sum(len(month.records) for month in book.months)
