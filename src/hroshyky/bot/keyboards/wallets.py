from collections.abc import Sequence
from enum import StrEnum

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from hroshyky.bot.formatting import SYMBOLS, format_money, wallet_title
from hroshyky.bot.texts import Texts
from hroshyky.domains.wallets.enums import Currency, WalletType
from hroshyky.domains.wallets.models import Wallet


class WalletsScreen(StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"
    ADD = "add"
    CANCEL = "cancel"


class OpenScreen(CallbackData, prefix="wallets"):
    screen: WalletsScreen


class WalletAction(StrEnum):
    VIEW = "view"
    ARCHIVE = "archive"
    RESTORE = "restore"


class WalletButton(CallbackData, prefix="wallet"):
    action: WalletAction
    wallet_id: int


class TypeChoice(CallbackData, prefix="wallet_type"):
    type: WalletType


class CurrencyChoice(CallbackData, prefix="currency"):
    currency: Currency


class ZeroBalance(CallbackData, prefix="zero_balance"):
    pass


def _add_wallets(builder: InlineKeyboardBuilder, wallets: Sequence[Wallet]) -> None:
    for wallet in wallets:
        balance = format_money(wallet.opening_balance, wallet.currency)
        builder.button(
            text=f"{wallet_title(wallet)}: {balance}",
            callback_data=WalletButton(action=WalletAction.VIEW, wallet_id=wallet.id),
        )


def active_wallets(wallets: Sequence[Wallet], archived: int, t: Texts) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    _add_wallets(builder, wallets)
    builder.button(text=t.add_wallet, callback_data=OpenScreen(screen=WalletsScreen.ADD))
    if archived:
        builder.button(
            text=t.archived_wallets.format(count=archived),
            callback_data=OpenScreen(screen=WalletsScreen.ARCHIVED),
        )
    return InlineKeyboardMarkup(inline_keyboard=builder.adjust(1).export())


def archived_wallets(wallets: Sequence[Wallet], t: Texts) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    _add_wallets(builder, wallets)
    builder.button(text=t.back, callback_data=OpenScreen(screen=WalletsScreen.ACTIVE))
    return InlineKeyboardMarkup(inline_keyboard=builder.adjust(1).export())


def wallet(wallet: Wallet, t: Texts) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if wallet.is_archived:
        text, action, back = t.restore, WalletAction.RESTORE, WalletsScreen.ARCHIVED
    else:
        text, action, back = t.archive, WalletAction.ARCHIVE, WalletsScreen.ACTIVE
    builder.button(text=text, callback_data=WalletButton(action=action, wallet_id=wallet.id))
    builder.button(text=t.back, callback_data=OpenScreen(screen=back))
    return InlineKeyboardMarkup(inline_keyboard=builder.adjust(1).export())


def _with_cancel(builder: InlineKeyboardBuilder, t: Texts, *sizes: int) -> InlineKeyboardMarkup:
    builder.button(text=t.cancel, callback_data=OpenScreen(screen=WalletsScreen.CANCEL))
    return InlineKeyboardMarkup(inline_keyboard=builder.adjust(*sizes, 1).export())


def ask_name(t: Texts) -> InlineKeyboardMarkup:
    return _with_cancel(InlineKeyboardBuilder(), t)


def ask_type(t: Texts) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for type_, name in t.wallet_types.items():
        builder.button(text=name, callback_data=TypeChoice(type=type_))
    return _with_cancel(builder, t, len(t.wallet_types))


def ask_currency(t: Texts) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for currency, symbol in SYMBOLS.items():
        builder.button(text=f"{currency} {symbol}", callback_data=CurrencyChoice(currency=currency))
    return _with_cancel(builder, t, len(SYMBOLS))


def ask_opening_balance(t: Texts) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=t.zero_balance, callback_data=ZeroBalance())
    return _with_cancel(builder, t, 1)
