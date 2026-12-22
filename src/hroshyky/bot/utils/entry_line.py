"""Reads an expense written in one line: `12.5 lunch cash` is an amount, a note and a wallet."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from hroshyky.domains.wallets.enums import Currency, WalletType
from hroshyky.domains.wallets.models import Wallet

# Up to 12 digits before the separator, which is what the database column holds.
_LINE = re.compile(
    r"\s*(?P<whole>[0-9]{1,3}(?:[ \u00a0][0-9]{3}){1,3}|[0-9]{1,12})(?:[.,](?P<cents>[0-9]{1,2}))?"
    r"(?:\s*(?P<currency>€|eur|євро|₴|uah|грн\.?))?"
    r"(?:\s+(?P<text>.*))?",
    re.IGNORECASE,
)
_CURRENCIES = {
    "€": Currency.EUR,
    "eur": Currency.EUR,
    "євро": Currency.EUR,
    "₴": Currency.UAH,
    "uah": Currency.UAH,
    "грн": Currency.UAH,
}
# What people call a wallet instead of its name.
_TYPE_WORDS = {
    WalletType.CASH: {"cash", "готівка", "готівкою", "нал", "налік"},
    WalletType.CARD: {"card", "картка", "карткою"},
}


@dataclass(frozen=True, slots=True)
class EntryLine:
    amount: Decimal
    # `None` when the line does not say it.
    currency: Currency | None
    text: str


def parse_entry(line: str) -> EntryLine | None:
    """Return `None` if the line does not start with a clear amount."""
    match = _LINE.fullmatch(line)
    if match is None:
        return None
    whole = re.sub(r"\s", "", match["whole"])
    currency = (match["currency"] or "").lower().rstrip(".")
    return EntryLine(
        amount=Decimal(f"{whole}.{match['cents'] or '0'}"),
        currency=_CURRENCIES.get(currency),
        text=(match["text"] or "").strip(),
    )


def take_wallet(text: str, wallets: Sequence[Wallet]) -> tuple[str, Wallet | None]:
    """Split `lunch cash` into the note and the wallet, if the text ends with one.

    A wallet is called by its name, or by its type when only one wallet has that type.
    """
    words = text.split()
    folded = [word.casefold() for word in words]
    for wallet in sorted(wallets, key=lambda wallet: len(wallet.name), reverse=True):
        name = wallet.name.casefold().split()
        if folded[-len(name) :] == name:
            return " ".join(words[: -len(name)]), wallet
    for type_, names in _TYPE_WORDS.items():
        if folded and folded[-1] in names:
            same_type = [wallet for wallet in wallets if wallet.type is type_]
            if len(same_type) == 1:
                return " ".join(words[:-1]), same_type[0]
    return text, None
