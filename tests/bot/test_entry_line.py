from decimal import Decimal

import pytest

from hroshyky.bot.utils.entry_line import EntryLine, parse_entry, take_wallet
from hroshyky.domains.wallets.enums import Currency, WalletType
from hroshyky.domains.wallets.models import Wallet

EUR, UAH = Currency.EUR, Currency.UAH


@pytest.mark.parametrize(
    ("line", "amount", "currency", "text"),
    [
        ("12.5 obed cash", "12.5", None, "obed cash"),
        ("  12,50   lunch ", "12.50", None, "lunch"),
        ("7", "7", None, ""),
        ("12€ lunch", "12", EUR, "lunch"),
        ("600 грн обід", "600", UAH, "обід"),
        ("600грн. обід", "600", UAH, "обід"),
        ("3 EUR", "3", EUR, ""),
        ("3 europe map", "3", None, "europe map"),
        ("1 250 rent", "1250", None, "rent"),
        ("1\N{NO-BREAK SPACE}250,50 rent", "1250.50", None, "rent"),
        ("5 200g of cheese", "5", None, "200g of cheese"),
        ("5 2 coffees", "5", None, "2 coffees"),
        ("999 999 999 999,99 yacht", "999999999999.99", None, "yacht"),
    ],
)
def test_parse_entry(line: str, amount: str, currency: Currency | None, text: str) -> None:
    assert parse_entry(line) == EntryLine(Decimal(amount), currency, text)


@pytest.mark.parametrize(
    "line", ["", "lunch 12", "-5 lunch", "1,250 rent", "12.505 x", "7up", "1234567890123 x", "٣ x"]
)
def test_parse_entry_refuses_what_it_cannot_be_sure_of(line: str) -> None:
    assert parse_entry(line) is None


def wallet(name: str, type: WalletType) -> Wallet:
    return Wallet(name=name, type=type, currency=EUR)


TATRA = wallet("Tatra", WalletType.CARD)
TATRA_CARD = wallet("Tatra card", WalletType.CARD)
POCKET = wallet("Гаманець", WalletType.CASH)


@pytest.mark.parametrize(
    ("text", "note", "expected"),
    [
        ("lunch tatra", "lunch", TATRA),
        ("lunch TATRA Card", "lunch", TATRA_CARD),
        ("tatra", "", TATRA),
        ("обід готівка", "обід", POCKET),
        ("trip to the tatra mountains", "trip to the tatra mountains", None),
        # Two wallets are cards.
        ("birthday card", "birthday card", None),
        ("", "", None),
    ],
)
def test_take_wallet(text: str, note: str, expected: Wallet | None) -> None:
    assert take_wallet(text, [TATRA, TATRA_CARD, POCKET]) == (note, expected)
