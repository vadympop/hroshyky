import datetime
from collections.abc import Sequence
from enum import StrEnum

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from hroshyky.bot.utils.formatting import category_name, transaction_label, wallet_title
from hroshyky.bot.utils.texts import Texts
from hroshyky.domains.categories.models import Category
from hroshyky.domains.transactions.enums import TransactionType
from hroshyky.domains.transactions.models import Transaction
from hroshyky.domains.wallets.models import Wallet


class TransactionAction(StrEnum):
    VIEW = "view"
    AMOUNT = "amount"
    CATEGORY = "category"
    WALLET = "wallet"
    SPLIT = "split"
    DATE = "date"
    NOTE = "note"
    REMOVE_NOTE = "remove_note"
    ITEMS = "items"
    DELETE = "delete"


class TransactionButton(CallbackData, prefix="transaction"):
    action: TransactionAction
    transaction_id: int


class CategoryChoice(CallbackData, prefix="tx_category"):
    transaction_id: int
    category_id: int


class CategoryGroup(CallbackData, prefix="tx_categories"):
    """Opens the children of a category."""

    transaction_id: int
    parent_id: int


class WalletChoice(CallbackData, prefix="tx_wallet"):
    transaction_id: int
    wallet_id: int


class SplitChoice(CallbackData, prefix="tx_split"):
    transaction_id: int
    wallet_id: int


class DateChoice(CallbackData, prefix="tx_date"):
    transaction_id: int
    # The day itself and not "yesterday", which means another day after midnight.
    ordinal: int


class HistoryPage(CallbackData, prefix="history"):
    offset: int


# What can be changed, by type. A wrong transfer or balance correction is deleted and made again.
_EDITS = {
    TransactionType.EXPENSE: (
        TransactionAction.AMOUNT,
        TransactionAction.CATEGORY,
        TransactionAction.WALLET,
        TransactionAction.SPLIT,
    ),
    TransactionType.INCOME: (TransactionAction.AMOUNT, TransactionAction.WALLET),
    TransactionType.TRANSFER: (),
    TransactionType.ADJUSTMENT: (),
}


def transaction(transaction: Transaction, t: Texts) -> InlineKeyboardMarkup:
    labels = {
        TransactionAction.AMOUNT: t.edit_amount,
        TransactionAction.CATEGORY: t.edit_category,
        TransactionAction.WALLET: t.edit_wallet,
        TransactionAction.SPLIT: t.split,
        TransactionAction.DATE: t.edit_date,
        TransactionAction.NOTE: t.edit_note,
        TransactionAction.ITEMS: t.show_items,
        TransactionAction.DELETE: t.delete,
    }
    has_items = transaction.bill is not None and transaction.bill.items
    builder = InlineKeyboardBuilder()
    for action in (
        *_EDITS[transaction.type],
        TransactionAction.DATE,
        TransactionAction.NOTE,
        *([TransactionAction.ITEMS] if has_items else []),
        TransactionAction.DELETE,
    ):
        _add_action(builder, labels[action], action, transaction)
    return InlineKeyboardMarkup(inline_keyboard=builder.adjust(2).export())


def categories(
    transaction: Transaction, tree: Sequence[tuple[Category, Sequence[Category]]], t: Texts
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for parent, children in tree:
        data: CallbackData = (
            CategoryGroup(transaction_id=transaction.id, parent_id=parent.id)
            if children
            else CategoryChoice(transaction_id=transaction.id, category_id=parent.id)
        )
        name = category_name(parent, t)
        builder.button(text=f"{name} »" if children else name, callback_data=data)
    return _with_back(builder, transaction, t)


def category_group(
    transaction: Transaction, parent: Category, children: Sequence[Category], t: Texts
) -> InlineKeyboardMarkup:
    """The parent itself comes first, for a shop visit that mixes its children."""
    builder = InlineKeyboardBuilder()
    for category in (parent, *children):
        builder.button(
            text=category_name(category, t),
            callback_data=CategoryChoice(transaction_id=transaction.id, category_id=category.id),
        )
    return _with_back(builder, transaction, t, TransactionAction.CATEGORY)


def wallets(
    transaction: Transaction,
    wallets: Sequence[Wallet],
    choice: type[WalletChoice] | type[SplitChoice],
    t: Texts,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for wallet in wallets:
        builder.button(
            text=wallet_title(wallet),
            callback_data=choice(transaction_id=transaction.id, wallet_id=wallet.id),
        )
    return _with_back(builder, transaction, t)


def dates(transaction: Transaction, today: datetime.date, t: Texts) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for text, ordinal in ((t.yesterday, today.toordinal() - 1), (t.today, today.toordinal())):
        builder.button(
            text=text, callback_data=DateChoice(transaction_id=transaction.id, ordinal=ordinal)
        )
    return _with_back(builder, transaction, t)


def note(transaction: Transaction, t: Texts) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if transaction.note:
        _add_action(builder, t.remove_note, TransactionAction.REMOVE_NOTE, transaction)
    return _with_back(builder, transaction, t)


def back(transaction: Transaction, t: Texts) -> InlineKeyboardMarkup:
    return _with_back(InlineKeyboardBuilder(), transaction, t)


def history(
    transactions: Sequence[Transaction],
    today: datetime.date,
    newer: int | None,
    older: int | None,
    t: Texts,
) -> InlineKeyboardMarkup:
    """`newer` and `older` are the offsets of the neighbouring pages."""
    builder = InlineKeyboardBuilder()
    for transaction in transactions:
        label = transaction_label(transaction, today, t)
        _add_action(builder, label, TransactionAction.VIEW, transaction)
    builder.adjust(1)
    pages = InlineKeyboardBuilder()
    if newer is not None:
        pages.button(text=t.newer, callback_data=HistoryPage(offset=newer))
    if older is not None:
        pages.button(text=t.older, callback_data=HistoryPage(offset=older))
    return InlineKeyboardMarkup(inline_keyboard=builder.attach(pages).export())


def _add_action(
    builder: InlineKeyboardBuilder, text: str, action: TransactionAction, transaction: Transaction
) -> None:
    builder.button(
        text=text, callback_data=TransactionButton(action=action, transaction_id=transaction.id)
    )


def _with_back(
    builder: InlineKeyboardBuilder,
    transaction: Transaction,
    t: Texts,
    action: TransactionAction = TransactionAction.VIEW,
) -> InlineKeyboardMarkup:
    """Two buttons in a row, then a button that leads back."""
    builder.adjust(2)
    last = InlineKeyboardBuilder()
    _add_action(last, t.back, action, transaction)
    return InlineKeyboardMarkup(inline_keyboard=builder.attach(last).export())
