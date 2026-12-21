"""How the bot writes dates, and writes and reads amounts of money."""

import datetime
import re
from decimal import Decimal

from hroshyky.bot.texts import Texts
from hroshyky.domains.wallets.enums import Currency, WalletType
from hroshyky.domains.wallets.models import Wallet

NBSP = "\N{NO-BREAK SPACE}"
SYMBOLS = {Currency.EUR: "€", Currency.UAH: "₴"}
WALLET_ICONS = {WalletType.CARD: "💳", WalletType.CASH: "💵", WalletType.OTHER: "👛"}

# Up to 12 digits before the separator, which is what the database column holds.
_AMOUNT = re.compile(r"([+-]?[0-9]{1,12})(?:[.,]([0-9]{1,2}))?")


def format_date(moment: datetime.datetime) -> str:
    return f"{moment:%d.%m.%Y}"


def format_money(amount: Decimal, currency: Currency) -> str:
    """`Decimal("1250.5")` in euros becomes `1 250,50 €`."""
    number = f"{amount:,.2f}".replace(",", NBSP).replace(".", ",")
    return f"{number}{NBSP}{SYMBOLS[currency]}"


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


def wallet_details(wallet: Wallet, t: Texts) -> str:
    balance = format_money(wallet.opening_balance, wallet.currency)
    details = t.wallet_details.format(wallet=wallet_title(wallet), balance=balance)
    return f"{details}\n{t.archived_mark}" if wallet.is_archived else details
