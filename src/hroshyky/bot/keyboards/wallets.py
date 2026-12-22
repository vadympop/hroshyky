from collections.abc import Mapping, Sequence
from decimal import Decimal
from enum import StrEnum

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from hroshyky.bot.keyboards.common import with_cancel
from hroshyky.bot.utils.consts import SYMBOLS
from hroshyky.bot.utils.formatting import format_money, wallet_title
from hroshyky.bot.utils.texts import Texts
from hroshyky.domains.wallets.enums import Currency, WalletType
from hroshyky.domains.wallets.models import Wallet


class WalletsScreen(StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"
    ADD = "add"


class OpenScreen(CallbackData, prefix="wallets"):
    screen: WalletsScreen


class WalletAction(StrEnum):
    VIEW = "view"
    ARCHIVE = "archive"
    RESTORE = "restore"
    SET_BALANCE = "set_balance"


class WalletButton(CallbackData, prefix="wallet"):
    action: WalletAction
    wallet_id: int


class TypeChoice(CallbackData, prefix="wallet_type"):
    type: WalletType


class CurrencyChoice(CallbackData, prefix="currency"):
    currency: Currency


class ZeroBalance(CallbackData, prefix="zero_balance"):
    pass


def _add_wallets(
    builder: InlineKeyboardBuilder, wallets: Sequence[Wallet], balances: Mapping[int, Decimal]
) -> None:
    for wallet in wallets:
        balance = format_money(balances[wallet.id], wallet.currency)
        builder.button(
            text=f"{wallet_title(wallet)}: {balance}",
            callback_data=WalletButton(action=WalletAction.VIEW, wallet_id=wallet.id),
        )


def active_wallets(
    wallets: Sequence[Wallet], balances: Mapping[int, Decimal], archived: int, t: Texts
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    _add_wallets(builder, wallets, balances)
    builder.button(text=t.add_wallet, callback_data=OpenScreen(screen=WalletsScreen.ADD))
    if archived:
        builder.button(
            text=t.archived_wallets.format(count=archived),
            callback_data=OpenScreen(screen=WalletsScreen.ARCHIVED),
        )
    return InlineKeyboardMarkup(inline_keyboard=builder.adjust(1).export())


def archived_wallets(
    wallets: Sequence[Wallet], balances: Mapping[int, Decimal], t: Texts
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    _add_wallets(builder, wallets, balances)
    builder.button(text=t.back, callback_data=OpenScreen(screen=WalletsScreen.ACTIVE))
    return InlineKeyboardMarkup(inline_keyboard=builder.adjust(1).export())


def wallet(wallet: Wallet, t: Texts) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if wallet.is_archived:
        text, action, back = t.restore, WalletAction.RESTORE, WalletsScreen.ARCHIVED
    else:
        text, action, back = t.archive, WalletAction.ARCHIVE, WalletsScreen.ACTIVE
        builder.button(
            text=t.set_balance,
            callback_data=WalletButton(action=WalletAction.SET_BALANCE, wallet_id=wallet.id),
        )
    builder.button(text=text, callback_data=WalletButton(action=action, wallet_id=wallet.id))
    builder.button(text=t.back, callback_data=OpenScreen(screen=back))
    return InlineKeyboardMarkup(inline_keyboard=builder.adjust(1).export())


def ask_name(t: Texts) -> InlineKeyboardMarkup:
    return with_cancel(InlineKeyboardBuilder(), t)


def ask_type(t: Texts) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for type_, name in t.wallet_types.items():
        builder.button(text=name, callback_data=TypeChoice(type=type_))
    return with_cancel(builder, t, len(t.wallet_types))


def ask_currency(t: Texts) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for currency, symbol in SYMBOLS.items():
        builder.button(text=f"{currency} {symbol}", callback_data=CurrencyChoice(currency=currency))
    return with_cancel(builder, t, len(SYMBOLS))


def ask_opening_balance(t: Texts) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=t.zero_balance, callback_data=ZeroBalance())
    return with_cancel(builder, t, 1)
