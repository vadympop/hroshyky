"""How the bot writes things, and how it reads dates and amounts of money."""

import datetime
import re
from decimal import Decimal

from hroshyky.bot.utils.texts import Texts
from hroshyky.domains.bills.models import Bill, BillItem
from hroshyky.domains.categories.models import Category
from hroshyky.domains.transactions.enums import TransactionType
from hroshyky.domains.transactions.models import Transaction
from hroshyky.domains.wallets.enums import Currency, WalletType
from hroshyky.domains.wallets.models import Wallet

NBSP = "\N{NO-BREAK SPACE}"
SYMBOLS = {Currency.EUR: "€", Currency.UAH: "₴"}
WALLET_ICONS = {WalletType.CARD: "💳", WalletType.CASH: "💵", WalletType.OTHER: "👛"}

# Up to 12 digits before the separator, which is what the database column holds.
_AMOUNT = re.compile(r"([+-]?[0-9]{1,12})(?:[.,]([0-9]{1,2}))?")
_DATE = re.compile(r"([0-9]{1,2})[./]([0-9]{1,2})(?:[./]([0-9]{4}|[0-9]{2}))?\.?")
_LABEL_LENGTH = 40
# Telegram takes 4096 characters in a message, and the items are not alone in it.
_ITEMS_LENGTH = 3000


def format_date(date: datetime.date) -> str:
    return f"{date:%d.%m.%Y}"


def parse_date(text: str, today: datetime.date) -> datetime.date | None:
    """Read `21.12` or `21.12.2026`. Without a year it is the latest such day, not a future one."""
    match = _DATE.fullmatch(text.strip())
    if match is None:
        return None
    day, month, year = match.groups()
    try:
        if year:
            return datetime.date(int(year) + (2000 if len(year) == 2 else 0), int(month), int(day))
        date = datetime.date(today.year, int(month), int(day))
        return date if date <= today else date.replace(year=today.year - 1)
    except ValueError:
        return None


def format_money(amount: Decimal, currency: Currency) -> str:
    """`Decimal("1250.5")` in euros becomes `1 250,50 €`."""
    number = f"{amount:,.2f}".replace(",", NBSP).replace(".", ",")
    return f"{number}{NBSP}{SYMBOLS[currency]}"


def format_change(amount: Decimal, currency: Currency) -> str:
    """Like `format_money`, with a plus for money that came in."""
    return f"{'+' if amount > 0 else ''}{format_money(amount, currency)}"


def parse_money(text: str) -> Decimal | None:
    """Read an amount typed by a person, or return `None`.

    `1,250` is refused: it could mean 1250 or 1.25.
    """
    cleaned = re.sub(r"[\s€₴]", "", text).replace("\N{MINUS SIGN}", "-")
    match = _AMOUNT.fullmatch(cleaned)
    if match is None:
        return None
    return Decimal(f"{match[1]}.{match[2] or '0'}")


def wallet_title(wallet: Wallet) -> str:
    return f"{WALLET_ICONS[wallet.type]} {wallet.name}"


def wallet_details(wallet: Wallet, balance: Decimal, t: Texts) -> str:
    details = t.wallet_details.format(
        wallet=wallet_title(wallet), balance=format_money(balance, wallet.currency)
    )
    return f"{details}\n{t.archived_mark}" if wallet.is_archived else details


def category_name(category: Category, t: Texts) -> str:
    if category.name is not None:
        return category.name
    return t.category_names[category.code] if category.code else ""


def transaction_details(transaction: Transaction, t: Texts) -> str:
    """Everything about a transaction, one thing in a line."""
    title = t.transaction_types[transaction.type]
    entries = transaction.entries
    lines = [title]
    if transaction.type in (TransactionType.EXPENSE, TransactionType.INCOME):
        lines = [f"{title}: {format_money(transaction.total, transaction.currency)}"]
    if transaction.type is TransactionType.EXPENSE:
        category = transaction.category
        lines.append(category_name(category, t) if category else t.no_category)
    if len(entries) == 1 and transaction.type is not TransactionType.ADJUSTMENT:
        lines.append(wallet_title(entries[0].wallet))
    else:
        lines += [
            f"{wallet_title(entry.wallet)}: {format_change(entry.amount, entry.wallet.currency)}"
            for entry in entries
        ]
    lines.append(f"📅 {format_date(transaction.date)}")
    if transaction.note:
        lines.append(f"📝 {transaction.note}")
    if transaction.bill:
        lines += _bill_summary(transaction.bill, transaction, t)
    return "\n".join(lines)


def bill_items(bill: Bill, t: Texts) -> str:
    """Everything that was bought, one thing in a line."""
    lines = [_bill_item(item, t) for item in bill.items]
    length = 0
    for index, line in enumerate(lines):
        length += len(line) + 1
        if length > _ITEMS_LENGTH:
            lines[index:] = [t.items_more.format(count=len(lines) - index)]
            break
    return "\n".join(lines)


def _bill_summary(bill: Bill, transaction: Transaction, t: Texts) -> list[str]:
    lines = [t.items_count.format(count=len(bill.items))] if bill.items else []
    # The user has changed the amount, or had entered it before the receipt was found.
    if transaction.currency is Currency.EUR and abs(bill.total) != transaction.total:
        lines.append(t.receipt_total.format(total=format_money(bill.total, Currency.EUR)))
    return lines


def _bill_item(item: BillItem, t: Texts) -> str:
    quantity = ""
    if item.quantity != 1:
        number = f"{item.quantity.normalize():f}".replace(".", ",")
        quantity = f", {number}{NBSP}{t.units[item.unit]}"
    line = f"• {item.name}{quantity}: {format_money(item.total, Currency.EUR)}"
    if item.discount:
        line += f" ({t.item_discount.format(amount=format_money(item.discount, Currency.EUR))})"
    return line


def transaction_label(transaction: Transaction, today: datetime.date, t: Texts) -> str:
    """A transaction on a button. The year is left out when it is the current one."""
    date = transaction.date
    day = f"{date:%d.%m}" if date.year == today.year else format_date(date)
    first, *others = transaction.entries
    if transaction.type is TransactionType.TRANSFER:
        amount = format_money(-first.amount, first.wallet.currency)
        name = f"{first.wallet.name} → {others[0].wallet.name}"
    else:
        total = sum((entry.amount for entry in transaction.entries), Decimal(0))
        amount = format_change(total, transaction.currency)
        category = transaction.category
        name = t.transaction_types[transaction.type]
        if category:
            name = category_name(category, t)
    label = f"{day}  {amount}  {transaction.note or name}"
    return label if len(label) <= _LABEL_LENGTH else f"{label[: _LABEL_LENGTH - 1]}…"
