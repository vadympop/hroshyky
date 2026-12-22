"""The history, and correcting or deleting what is in it."""

import datetime

from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from hroshyky.bot.handlers.common import show
from hroshyky.bot.keyboards import transactions as keyboards
from hroshyky.bot.keyboards.transactions import (
    CategoryChoice,
    CategoryGroup,
    DateChoice,
    HistoryPage,
    SplitChoice,
    TransactionAction,
    TransactionButton,
    WalletChoice,
)
from hroshyky.bot.utils.consts import HISTORY_PAGE_SIZE
from hroshyky.bot.utils.filters import Answer, MenuButton
from hroshyky.bot.utils.formatting import bill_items, parse_date, parse_money, transaction_details
from hroshyky.bot.utils.texts import Texts
from hroshyky.domains.categories.exceptions import CategoryNotFoundError
from hroshyky.domains.services import Services
from hroshyky.domains.transactions.models import Transaction
from hroshyky.domains.transactions.service import today
from hroshyky.domains.users.models import User


class EditTransaction(StatesGroup):
    """What the bot waits for. The data has the ID of the transaction."""

    amount = State()
    split_amount = State()
    date = State()
    note = State()


def create_router() -> Router:
    router = Router(name="transactions")
    message, callback = router.message, router.callback_query

    message.register(show_history, Command("history"))
    message.register(show_history, MenuButton("menu_history"))
    callback.register(show_page, HistoryPage.filter())

    for action, handler in (
        (TransactionAction.VIEW, view),
        (TransactionAction.AMOUNT, ask_amount),
        (TransactionAction.CATEGORY, ask_category),
        (TransactionAction.WALLET, ask_wallet),
        (TransactionAction.SPLIT, ask_split_wallet),
        (TransactionAction.DATE, ask_date),
        (TransactionAction.NOTE, ask_note),
        (TransactionAction.REMOVE_NOTE, remove_note),
        (TransactionAction.ITEMS, show_items),
        (TransactionAction.DELETE, delete),
    ):
        callback.register(handler, TransactionButton.filter(F.action == action))
    callback.register(open_group, CategoryGroup.filter())
    callback.register(set_category, CategoryChoice.filter())
    callback.register(set_wallet, WalletChoice.filter())
    callback.register(ask_split_amount, SplitChoice.filter())
    callback.register(set_date, DateChoice.filter())

    message.register(type_amount, StateFilter(EditTransaction.amount), Answer())
    message.register(type_split_amount, StateFilter(EditTransaction.split_amount), Answer())
    message.register(type_date, StateFilter(EditTransaction.date), Answer())
    message.register(type_note, StateFilter(EditTransaction.note), Answer())
    return router


# History


async def show_history(
    message: Message, state: FSMContext, services: Services, user: User, t: Texts
) -> None:
    await state.clear()
    await _show_page(message, 0, services, user, t)


async def show_page(
    callback: CallbackQuery, callback_data: HistoryPage, services: Services, user: User, t: Texts
) -> None:
    await _show_page(callback, max(callback_data.offset, 0), services, user, t)


async def _show_page(
    event: Message | CallbackQuery, offset: int, services: Services, user: User, t: Texts
) -> None:
    # One more than fits, to know if there is another page.
    found = await services.transactions.list_latest(user.id, HISTORY_PAGE_SIZE + 1, offset)
    newer = max(offset - HISTORY_PAGE_SIZE, 0) if offset else None
    older = offset + HISTORY_PAGE_SIZE if len(found) > HISTORY_PAGE_SIZE else None
    await show(
        event,
        t.history if found else t.no_history,
        keyboards.history(found[:HISTORY_PAGE_SIZE], today(), newer, older, t),
    )


# Buttons under a transaction


async def view(
    callback: CallbackQuery,
    callback_data: TransactionButton,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    await state.clear()
    transaction = await services.transactions.get(user.id, callback_data.transaction_id)
    await _show_transaction(callback, transaction, t)


async def ask_amount(
    callback: CallbackQuery,
    callback_data: TransactionButton,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    transaction = await services.transactions.get(user.id, callback_data.transaction_id)
    await _wait_for(state, EditTransaction.amount, transaction)
    await _ask(callback, transaction, t.ask_new_amount, keyboards.back(transaction, t), t)


async def ask_category(
    callback: CallbackQuery,
    callback_data: TransactionButton,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    await state.clear()
    transaction = await services.transactions.get(user.id, callback_data.transaction_id)
    tree = await services.categories.get_tree(user.id)
    await _ask(callback, transaction, t.ask_category, keyboards.categories(transaction, tree, t), t)


async def open_group(
    callback: CallbackQuery,
    callback_data: CategoryGroup,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    await state.clear()
    transaction = await services.transactions.get(user.id, callback_data.transaction_id)
    for parent, children in await services.categories.get_tree(user.id):
        if parent.id == callback_data.parent_id:
            markup = keyboards.category_group(transaction, parent, children, t)
            await _ask(callback, transaction, t.ask_category, markup, t)
            return
    raise CategoryNotFoundError


async def ask_wallet(
    callback: CallbackQuery,
    callback_data: TransactionButton,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    await state.clear()
    transaction = await services.transactions.get(user.id, callback_data.transaction_id)
    wallets = await services.wallets.list_active(user.id)
    if len(transaction.entries) == 1:
        wallets = [w for w in wallets if w.id != transaction.entries[0].wallet_id]
    if not wallets:
        await callback.answer(t.no_other_wallet, show_alert=True)
        return
    markup = keyboards.wallets(transaction, wallets, WalletChoice, t)
    await _ask(callback, transaction, t.ask_wallet, markup, t)


async def ask_split_wallet(
    callback: CallbackQuery,
    callback_data: TransactionButton,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    await state.clear()
    transaction = await services.transactions.get(user.id, callback_data.transaction_id)
    used = {entry.wallet_id for entry in transaction.entries}
    wallets = [
        wallet
        for wallet in await services.wallets.list_active(user.id)
        if wallet.currency is transaction.currency and wallet.id not in used
    ]
    if not wallets:
        await callback.answer(t.no_wallet_to_split, show_alert=True)
        return
    markup = keyboards.wallets(transaction, wallets, SplitChoice, t)
    await _ask(callback, transaction, t.ask_split_wallet, markup, t)


async def ask_split_amount(
    callback: CallbackQuery,
    callback_data: SplitChoice,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    transaction = await services.transactions.get(user.id, callback_data.transaction_id)
    wallet = await services.wallets.get(user.id, callback_data.wallet_id)
    await _wait_for(state, EditTransaction.split_amount, transaction, wallet_id=wallet.id)
    question = t.ask_split_amount.format(wallet=wallet.name)
    await _ask(callback, transaction, question, keyboards.back(transaction, t), t)


async def ask_date(
    callback: CallbackQuery,
    callback_data: TransactionButton,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    transaction = await services.transactions.get(user.id, callback_data.transaction_id)
    await _wait_for(state, EditTransaction.date, transaction)
    await _ask(callback, transaction, t.ask_date, keyboards.dates(transaction, today(), t), t)


async def ask_note(
    callback: CallbackQuery,
    callback_data: TransactionButton,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    transaction = await services.transactions.get(user.id, callback_data.transaction_id)
    await _wait_for(state, EditTransaction.note, transaction)
    await _ask(callback, transaction, t.ask_note, keyboards.note(transaction, t), t)


async def remove_note(
    callback: CallbackQuery,
    callback_data: TransactionButton,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    await state.clear()
    transaction = await services.transactions.set_note(user.id, callback_data.transaction_id, "")
    await _show_transaction(callback, transaction, t)


async def show_items(
    callback: CallbackQuery,
    callback_data: TransactionButton,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    await state.clear()
    transaction = await services.transactions.get(user.id, callback_data.transaction_id)
    items = bill_items(transaction.bill, t) if transaction.bill else ""
    await _ask(callback, transaction, items, keyboards.back(transaction, t), t)


async def delete(
    callback: CallbackQuery,
    callback_data: TransactionButton,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    await state.clear()
    transaction = await services.transactions.delete(user.id, callback_data.transaction_id)
    # The details stay in the chat, so a wrong tap can be entered again.
    await show(callback, f"{t.deleted}\n\n{transaction_details(transaction, t)}")


# Answers chosen with a button


async def set_category(
    callback: CallbackQuery,
    callback_data: CategoryChoice,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    await state.clear()
    transaction = await services.transactions.set_category(
        user.id, callback_data.transaction_id, callback_data.category_id
    )
    await _show_transaction(callback, transaction, t)


async def set_wallet(
    callback: CallbackQuery,
    callback_data: WalletChoice,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    await state.clear()
    transaction = await services.transactions.set_wallet(
        user.id, callback_data.transaction_id, callback_data.wallet_id
    )
    await _show_transaction(callback, transaction, t)


async def set_date(
    callback: CallbackQuery,
    callback_data: DateChoice,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    await state.clear()
    transaction = await services.transactions.set_date(
        user.id, callback_data.transaction_id, datetime.date.fromordinal(callback_data.ordinal)
    )
    await _show_transaction(callback, transaction, t)


# Typed answers. A refused one raises, and the bot keeps waiting for another.


async def type_amount(
    message: Message, state: FSMContext, services: Services, user: User, t: Texts
) -> None:
    amount = parse_money(message.text or "")
    if amount is None:
        await message.answer(t.bad_amount)
        return
    data = await state.get_data()
    transaction = await services.transactions.set_amount(user.id, data["transaction_id"], amount)
    await state.clear()
    await _show_transaction(message, transaction, t)


async def type_split_amount(
    message: Message, state: FSMContext, services: Services, user: User, t: Texts
) -> None:
    amount = parse_money(message.text or "")
    if amount is None:
        await message.answer(t.bad_amount)
        return
    data = await state.get_data()
    transaction = await services.transactions.split(
        user.id, data["transaction_id"], data["wallet_id"], amount
    )
    await state.clear()
    await _show_transaction(message, transaction, t)


async def type_date(
    message: Message, state: FSMContext, services: Services, user: User, t: Texts
) -> None:
    date = parse_date(message.text or "", today())
    if date is None:
        await message.answer(t.bad_date)
        return
    data = await state.get_data()
    transaction = await services.transactions.set_date(user.id, data["transaction_id"], date)
    await state.clear()
    await _show_transaction(message, transaction, t)


async def type_note(
    message: Message, state: FSMContext, services: Services, user: User, t: Texts
) -> None:
    data = await state.get_data()
    transaction = await services.transactions.set_note(
        user.id, data["transaction_id"], message.text or ""
    )
    await state.clear()
    await _show_transaction(message, transaction, t)


async def _wait_for(
    state: FSMContext, question: State, transaction: Transaction, **data: int
) -> None:
    await state.set_state(question)
    await state.set_data({"transaction_id": transaction.id, **data})


async def _ask(
    callback: CallbackQuery,
    transaction: Transaction,
    question: str,
    markup: InlineKeyboardMarkup,
    t: Texts,
) -> None:
    await show(callback, f"{transaction_details(transaction, t)}\n\n{question}", markup)


async def _show_transaction(
    event: Message | CallbackQuery, transaction: Transaction, t: Texts
) -> None:
    await show(event, transaction_details(transaction, t), keyboards.transaction(transaction, t))
