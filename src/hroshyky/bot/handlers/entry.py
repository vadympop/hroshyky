"""Adding an expense or an income. It is saved at once, and buttons under it correct mistakes."""

from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from hroshyky.bot.handlers.common import show
from hroshyky.bot.keyboards import transactions as keyboards
from hroshyky.bot.keyboards import wallets as wallet_keyboards
from hroshyky.bot.keyboards.common import with_cancel
from hroshyky.bot.utils.entry_line import parse_entry, take_wallet
from hroshyky.bot.utils.filters import Answer, MenuButton
from hroshyky.bot.utils.formatting import transaction_details
from hroshyky.bot.utils.texts import Texts
from hroshyky.domains.services import Services
from hroshyky.domains.transactions.enums import TransactionType
from hroshyky.domains.users.models import User


class NewEntry(StatesGroup):
    expense = State()
    income = State()


def create_router() -> Router:
    router = Router(name="entry")
    message = router.message

    message.register(ask_expense, Command("expense"))
    message.register(ask_expense, MenuButton("menu_expense"))
    message.register(ask_income, Command("income"))
    message.register(ask_income, MenuButton("menu_income"))
    message.register(add_income, StateFilter(NewEntry.income), Answer())
    message.register(add_expense, StateFilter(NewEntry.expense), Answer())
    # Outside a dialog, a message that starts with a number is an expense.
    message.register(add_expense, StateFilter(None), F.text.regexp(r"\s*[0-9]"))
    return router


async def ask_expense(
    message: Message, state: FSMContext, services: Services, user: User, t: Texts
) -> None:
    await _ask(message, NewEntry.expense, t.ask_expense, state, services, user, t)


async def ask_income(
    message: Message, state: FSMContext, services: Services, user: User, t: Texts
) -> None:
    await _ask(message, NewEntry.income, t.ask_income, state, services, user, t)


async def add_expense(
    message: Message, state: FSMContext, services: Services, user: User, t: Texts
) -> None:
    await _add(message, TransactionType.EXPENSE, state, services, user, t)


async def add_income(
    message: Message, state: FSMContext, services: Services, user: User, t: Texts
) -> None:
    await _add(message, TransactionType.INCOME, state, services, user, t)


async def _ask(
    message: Message,
    question: State,
    text: str,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    await state.clear()
    if not await services.wallets.list_active(user.id):
        await _ask_for_wallet(message, services, user, t)
        return
    await state.set_state(question)
    await show(message, text, with_cancel(InlineKeyboardBuilder(), t))


async def _add(
    message: Message,
    type: TransactionType,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    entry = parse_entry(message.text or "")
    if entry is None:
        await message.answer(t.bad_entry)
        return
    wallets = await services.wallets.list_active(user.id)
    if not wallets:
        await _ask_for_wallet(message, services, user, t)
        return
    possible = [w for w in wallets if entry.currency in (None, w.currency)]
    note, wallet = take_wallet(entry.text, possible)
    wallet = wallet or await services.transactions.default_wallet(user.id, entry.currency)
    if wallet is None:
        await message.answer(t.no_wallet_in_currency)
        return

    # A refused amount or note raises here, and the dialog stays open for another try.
    if type is TransactionType.INCOME:
        transaction = await services.transactions.add_income(user.id, wallet.id, entry.amount, note)
    else:
        transaction = await services.transactions.add_expense(
            user.id, wallet.id, entry.amount, note
        )
    await state.clear()

    text = f"{t.saved}\n\n{transaction_details(transaction, t)}"
    if type is TransactionType.EXPENSE and transaction.category is None:
        tree = await services.categories.get_tree(user.id)
        await show(
            message,
            f"{text}\n\n{t.ask_category}",
            keyboards.categories(transaction, tree, t),
        )
    else:
        await show(message, text, keyboards.transaction(transaction, t))


async def _ask_for_wallet(message: Message, services: Services, user: User, t: Texts) -> None:
    archived = await services.wallets.list_archived(user.id)
    await show(message, t.no_wallets, wallet_keyboards.active_wallets([], {}, len(archived), t))
