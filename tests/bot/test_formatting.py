import datetime
from decimal import Decimal

import pytest

from hroshyky.bot.utils.formatting import format_money, parse_date, parse_money
from hroshyky.domains.wallets.enums import Currency


@pytest.mark.parametrize(
    ("amount", "currency", "expected"),
    [
        ("0", Currency.EUR, "0,00 €"),
        ("1250.5", Currency.EUR, "1 250,50 €"),
        ("-1234567.89", Currency.UAH, "-1 234 567,89 ₴"),
    ],
)
def test_format_money(amount: str, currency: Currency, expected: str) -> None:
    assert format_money(Decimal(amount), currency).replace("\N{NO-BREAK SPACE}", " ") == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("0", "0"),
        ("1250,50", "1250.50"),
        ("1250.5", "1250.5"),
        (" 1 250,50 € ", "1250.50"),
        ("1\N{NO-BREAK SPACE}250 ₴", "1250"),
        ("-20", "-20"),
        ("\N{MINUS SIGN}20", "-20"),
        ("999999999999,99", "999999999999.99"),
    ],
)
def test_parse_money(text: str, expected: str) -> None:
    assert parse_money(text) == Decimal(expected)


@pytest.mark.parametrize(
    "text", ["", "abc", "1,250", "1.250,50", "1,2,3", "12 USD", "1e5", "NaN", "1000000000000", "٣"]
)
def test_parse_money_refuses_what_it_cannot_be_sure_of(text: str) -> None:
    assert parse_money(text) is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("21.12", "2026-12-21"),
        (" 1.2. ", "2026-02-01"),
        ("22.12", "2025-12-22"),
        ("5/3/25", "2025-03-05"),
        ("22.12.2026", "2026-12-22"),
    ],
)
def test_parse_date(text: str, expected: str) -> None:
    today = datetime.date(2026, 12, 21)

    assert parse_date(text, today) == datetime.date.fromisoformat(expected)


@pytest.mark.parametrize("text", ["", "21", "31.02", "29.02", "21.12.026", "yesterday", "21-12"])
def test_parse_date_refuses_what_is_not_a_date(text: str) -> None:
    assert parse_date(text, datetime.date(2026, 12, 21)) is None
