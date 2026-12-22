from decimal import Decimal
from typing import Any

from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from hroshyky.bot.handlers.common import show
from hroshyky.bot.keyboards import wallets as keyboards
from hroshyky.bot.keyboards.common import with_cancel
from hroshyky.bot.keyboards.wallets import OpenScreen, WalletAction, WalletButton, WalletsScreen
from hroshyky.bot.utils.filters import Answer, MenuButton
from hroshyky.bot.utils.formatting import parse_money, wallet_details
from hroshyky.bot.utils.texts import Texts
from hroshyky.domains.services import Services
from hroshyky.domains.users.models import User
from hroshyky.domains.wallets.enums import Currency, WalletType
from hroshyky.domains.wallets.models import Wallet


class NewWallet(StatesGroup):
    name = State()
    type = State()
    currency = State()
    opening_balance = State()


class SetBalance(StatesGroup):
    balance = State()


def create_router() -> Router:
    router = Router(name="wallets")
    message, callback = router.message, router.callback_query

    message.register(show_active, Command("wallets"))
    message.register(show_active, MenuButton("menu_wallets"))
    callback.register(show_active, OpenScreen.filter(F.screen == WalletsScreen.ACTIVE))
    callback.register(show_archived, OpenScreen.filter(F.screen == WalletsScreen.ARCHIVED))

    callback.register(show_wallet, WalletButton.filter(F.action == WalletAction.VIEW))
    callback.register(archive, WalletButton.filter(F.action == WalletAction.ARCHIVE))
    callback.register(restore, WalletButton.filter(F.action == WalletAction.RESTORE))

    callback.register(ask_balance, WalletButton.filter(F.action == WalletAction.SET_BALANCE))
    message.register(set_balance, StateFilter(SetBalance.balance), Answer())

    callback.register(start_adding, OpenScreen.filter(F.screen == WalletsScreen.ADD))
    message.register(set_name, StateFilter(NewWallet.name), Answer())
    callback.register(set_type, StateFilter(NewWallet.type), keyboards.TypeChoice.filter())
    callback.register(
        set_currency, StateFilter(NewWallet.currency), keyboards.CurrencyChoice.filter()
    )
    message.register(set_opening_balance, StateFilter(NewWallet.opening_balance), Answer())
    callback.register(
        set_zero_balance, StateFilter(NewWallet.opening_balance), keyboards.ZeroBalance.filter()
    )
    return router


async def show_active(
    event: Message | CallbackQuery, state: FSMContext, services: Services, user: User, t: Texts
) -> None:
    await state.clear()
    wallets = await services.wallets.list_active(user.id)
    archived = await services.wallets.list_archived(user.id)
    await show(
        event,
        t.wallets if wallets else t.no_wallets,
        keyboards.active_wallets(
            wallets, await services.wallets.balances(user.id), len(archived), t
        ),
    )


async def show_archived(callback: CallbackQuery, services: Services, user: User, t: Texts) -> None:
    wallets = await services.wallets.list_archived(user.id)
    text = t.archived_title if wallets else t.no_archived
    balances = await services.wallets.balances(user.id)
    await show(callback, text, keyboards.archived_wallets(wallets, balances, t))


async def show_wallet(
    callback: CallbackQuery,
    callback_data: WalletButton,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    wallet = await services.wallets.get(user.id, callback_data.wallet_id)
    await show_details(callback, wallet, services, t)


async def archive(
    callback: CallbackQuery,
    callback_data: WalletButton,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    wallet = await services.wallets.archive(user.id, callback_data.wallet_id)
    await show_details(callback, wallet, services, t)


async def restore(
    callback: CallbackQuery,
    callback_data: WalletButton,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    wallet = await services.wallets.restore(user.id, callback_data.wallet_id)
    await show_details(callback, wallet, services, t)


async def ask_balance(
    callback: CallbackQuery,
    callback_data: WalletButton,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    wallet = await services.wallets.get(user.id, callback_data.wallet_id)
    await state.set_state(SetBalance.balance)
    await state.set_data({"wallet_id": wallet.id})
    question = t.ask_balance.format(wallet=wallet.name)
    await show(callback, question, with_cancel(InlineKeyboardBuilder(), t))


async def set_balance(
    message: Message, state: FSMContext, services: Services, user: User, t: Texts
) -> None:
    balance = parse_money(message.text or "")
    if balance is None:
        await message.answer(t.bad_amount)
        return
    wallet_id = (await state.get_data())["wallet_id"]
    adjustment = await services.transactions.adjust_balance(user.id, wallet_id, balance)
    await state.clear()
    wallet = await services.wallets.get(user.id, wallet_id)
    title = t.balance_changed if adjustment else t.balance_was_right
    await show_details(message, wallet, services, t, title)


async def start_adding(callback: CallbackQuery, state: FSMContext, t: Texts) -> None:
    await state.set_state(NewWallet.name)
    await show(callback, t.ask_name, keyboards.ask_name(t))


async def set_name(
    message: Message, state: FSMContext, services: Services, user: User, t: Texts
) -> None:
    # A bad name raises here, and the dialog stays on this step.
    name = await services.wallets.check_name(user.id, message.text or "")
    await state.update_data(name=name)
    await state.set_state(NewWallet.type)
    await show(message, t.ask_type, keyboards.ask_type(t))


async def set_type(
    callback: CallbackQuery, callback_data: keyboards.TypeChoice, state: FSMContext, t: Texts
) -> None:
    await state.update_data(type=callback_data.type.value)
    await state.set_state(NewWallet.currency)
    await show(callback, t.ask_currency, keyboards.ask_currency(t))


async def set_currency(
    callback: CallbackQuery, callback_data: keyboards.CurrencyChoice, state: FSMContext, t: Texts
) -> None:
    await state.update_data(currency=callback_data.currency.value)
    await state.set_state(NewWallet.opening_balance)
    await show(callback, t.ask_opening_balance, keyboards.ask_opening_balance(t))


async def set_opening_balance(
    message: Message, state: FSMContext, services: Services, user: User, t: Texts
) -> None:
    amount = parse_money(message.text or "")
    if amount is None:
        await message.answer(t.bad_amount)
        return
    await create_wallet(message, amount, state, services, user, t)


async def set_zero_balance(
    callback: CallbackQuery, state: FSMContext, services: Services, user: User, t: Texts
) -> None:
    await create_wallet(callback, Decimal(0), state, services, user, t)


async def create_wallet(
    event: Message | CallbackQuery,
    opening_balance: Decimal,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    data: dict[str, Any] = await state.get_data()
    # The dialog is over whatever happens next, so a repeated tap cannot create a second wallet.
    await state.clear()
    wallet = await services.wallets.create(
        user.id,
        name=data["name"],
        type=WalletType(data["type"]),
        currency=Currency(data["currency"]),
        opening_balance=opening_balance,
    )
    await show_details(event, wallet, services, t, t.wallet_created)


async def show_details(
    event: Message | CallbackQuery, wallet: Wallet, services: Services, t: Texts, title: str = ""
) -> None:
    balances = await services.wallets.balances(wallet.user_id)
    details = wallet_details(wallet, balances[wallet.id], t)
    await show(event, f"{title}\n\n{details}".lstrip(), keyboards.wallet(wallet, t))
