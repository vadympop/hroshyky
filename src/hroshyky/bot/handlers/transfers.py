from decimal import Decimal

from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from hroshyky.bot.handlers.common import show
from hroshyky.bot.keyboards import transactions as transaction_keyboards
from hroshyky.bot.keyboards import transfers as keyboards
from hroshyky.bot.keyboards.common import with_cancel
from hroshyky.bot.keyboards.transfers import TransferChoice, TransferSide
from hroshyky.bot.utils.filters import Answer, MenuButton
from hroshyky.bot.utils.formatting import parse_money, transaction_details
from hroshyky.bot.utils.texts import Texts
from hroshyky.domains.services import Services
from hroshyky.domains.transactions.exceptions import InvalidAmountError
from hroshyky.domains.users.models import User


class NewTransfer(StatesGroup):
    source = State()
    target = State()
    amount = State()
    # Only between currencies: what arrived in the other wallet.
    received = State()


def create_router() -> Router:
    router = Router(name="transfers")
    message, callback = router.message, router.callback_query

    message.register(start, Command("transfer"))
    message.register(start, MenuButton("menu_transfer"))
    callback.register(
        set_source,
        StateFilter(NewTransfer.source),
        TransferChoice.filter(F.side == TransferSide.SOURCE),
    )
    callback.register(
        set_target,
        StateFilter(NewTransfer.target),
        TransferChoice.filter(F.side == TransferSide.TARGET),
    )
    message.register(set_amount, StateFilter(NewTransfer.amount), Answer())
    message.register(set_received, StateFilter(NewTransfer.received), Answer())
    return router


async def start(
    message: Message, state: FSMContext, services: Services, user: User, t: Texts
) -> None:
    await state.clear()
    wallets = await services.wallets.list_active(user.id)
    if len(wallets) < 2:
        await message.answer(t.transfer_needs_wallets)
        return
    await state.set_state(NewTransfer.source)
    await show(message, t.ask_source, keyboards.wallets(wallets, TransferSide.SOURCE, t))


async def set_source(
    callback: CallbackQuery,
    callback_data: TransferChoice,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    source = await services.wallets.get(user.id, callback_data.wallet_id)
    others = [w for w in await services.wallets.list_active(user.id) if w.id != source.id]
    await state.update_data(source_id=source.id)
    await state.set_state(NewTransfer.target)
    await show(
        callback,
        t.ask_target.format(source=source.name),
        keyboards.wallets(others, TransferSide.TARGET, t),
    )


async def set_target(
    callback: CallbackQuery,
    callback_data: TransferChoice,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    source = await services.wallets.get(user.id, (await state.get_data())["source_id"])
    target = await services.wallets.get(user.id, callback_data.wallet_id)
    await state.update_data(target_id=target.id)
    await state.set_state(NewTransfer.amount)
    question = t.ask_transfer_amount.format(
        source=source.name, target=target.name, currency=source.currency
    )
    await show(callback, question, with_cancel(InlineKeyboardBuilder(), t))


async def set_amount(
    message: Message, state: FSMContext, services: Services, user: User, t: Texts
) -> None:
    amount = parse_money(message.text or "")
    if amount is None:
        await message.answer(t.bad_amount)
        return
    data = await state.get_data()
    source = await services.wallets.get(user.id, data["source_id"])
    target = await services.wallets.get(user.id, data["target_id"])
    if source.currency is target.currency:
        await _save(message, amount, None, state, services, user, t)
        return
    if amount <= 0:
        raise InvalidAmountError
    # As text, because a dialog is stored as JSON.
    await state.update_data(amount=str(amount))
    await state.set_state(NewTransfer.received)
    question = t.ask_received.format(target=target.name, currency=target.currency)
    await show(message, question, with_cancel(InlineKeyboardBuilder(), t))


async def set_received(
    message: Message, state: FSMContext, services: Services, user: User, t: Texts
) -> None:
    received = parse_money(message.text or "")
    if received is None:
        await message.answer(t.bad_amount)
        return
    amount = Decimal((await state.get_data())["amount"])
    await _save(message, amount, received, state, services, user, t)


async def _save(
    message: Message,
    amount: Decimal,
    received: Decimal | None,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    data = await state.get_data()
    # A refused amount raises here, and the dialog stays open for another try.
    transaction = await services.transactions.transfer(
        user.id, data["source_id"], data["target_id"], amount, received
    )
    await state.clear()
    await show(
        message,
        f"{t.saved}\n\n{transaction_details(transaction, t)}",
        transaction_keyboards.transaction(transaction, t),
    )
