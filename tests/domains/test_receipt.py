import datetime
from decimal import Decimal

import pytest

from hroshyky.domains.bills.enums import ItemType, Unit
from hroshyky.domains.bills.receipt import Receipt, ReceiptCode, short_shop_name
from tests.receipts import OFFLINE, RECEIPT_ID, payload


@pytest.mark.parametrize(
    "text",
    [
        RECEIPT_ID,
        f"UID: {RECEIPT_ID.lower()}\n",
        RECEIPT_ID.replace("O-", "0-"),
        RECEIPT_ID.replace("O-", "О-"),  # Cyrillic
        RECEIPT_ID.replace("O-", "O–"),
    ],
)
def test_receipt_id_is_found_in_a_text(text: str) -> None:
    code = ReceiptCode.find(text)

    assert code == ReceiptCode(RECEIPT_ID, {"receiptId": RECEIPT_ID})


@pytest.mark.parametrize(
    "text",
    [
        "",
        "12.5 lunch",
        RECEIPT_ID[:-1],
        f"{RECEIPT_ID}0",
        "https://example.com",
        OFFLINE.replace("251226", "251399"),
    ],
)
def test_other_texts_have_no_code(text: str) -> None:
    assert ReceiptCode.find(text) is None


def test_offline_code_says_more() -> None:
    code = ReceiptCode.find(OFFLINE)

    assert code is not None
    assert (code.text, code.date, code.total) == (
        OFFLINE,
        datetime.date(2025, 12, 26),
        Decimal("12.34"),
    )
    assert code.query == {
        "okp": "01234567-89ABCDEF-01234567-89ABCDEF-01234567",
        "cashRegisterCode": "88812345678900001",
        "issueDateFormatted": "26.12.2025 09:30:00",
        "receiptNumber": "15",
        "totalAmount": "12.34",
    }


def test_receipt() -> None:
    receipt = Receipt.from_payload(payload())

    assert receipt.shop == "Lidl"
    assert receipt.issued_at.isoformat() == "2026-04-02T23:30:00+02:00"
    assert receipt.total == Decimal("0.61")
    roll, carrots = receipt.items
    assert (roll.name, roll.quantity, roll.unit, roll.total) == (
        "Rožok",
        Decimal(2),
        Unit.PIECE,
        Decimal("0.26"),
    )
    assert (carrots.quantity, carrots.unit) == (Decimal("0.35"), Unit.KILOGRAM)
    assert carrots.vat_rate == 19


def test_discount_belongs_to_the_item_above() -> None:
    receipt = Receipt.from_payload(
        payload(("K", "Koláč", 1, 0.59), ("Z", "Zľava", 1, -0.2), ("Z", "Kupón", 1, -0.1))
    )

    [cake] = receipt.items
    assert (cake.total, cake.discount) == (Decimal("0.29"), Decimal("0.30"))


def test_discount_that_is_too_large_for_the_item_stays_apart() -> None:
    receipt = Receipt.from_payload(
        payload(("K", "Stôl", 1, 90), ("K", "Rožok", 1, 0.2), ("Z", "Zľava", 1, -9))
    )

    assert [(item.type, item.total) for item in receipt.items] == [
        (ItemType.SALE, 90),
        (ItemType.SALE, Decimal("0.20")),
        (ItemType.DISCOUNT, -9),
    ]


def test_other_kinds_of_lines() -> None:
    receipt = Receipt.from_payload(
        payload(("V", "Lampa", 1, -10), ("VO", "Fľaša", 3, -0.45), ("OZ", "Záloha", 1, -5))
    )

    assert [item.type for item in receipt.items] == [
        ItemType.RETURN,
        ItemType.DEPOSIT_RETURN,
        ItemType.OTHER,
    ]
    assert receipt.total == Decimal("-15.45")


def test_receipt_without_items() -> None:
    assert Receipt.from_payload(payload(items=None)).items == ()


@pytest.mark.parametrize("changes", [{"issueDate": "2026-04-02"}, {"totalPrice": None}])
def test_unknown_format(changes: dict[str, str | None]) -> None:
    with pytest.raises(ValueError, match=r".+"):
        Receipt.from_payload(payload(**changes))


@pytest.mark.parametrize(
    ("name", "short"),
    [
        ("Kaufland Slovenská republika v.o.s.", "Kaufland"),
        ("Lidl Slovenská republika, s.r.o.", "Lidl"),
        ("TESCO STORES SR, a.s.", "TESCO STORES"),
        ("BILLA  s. r. o.", "BILLA"),
        ("Pekáreň, spol. s r.o.", "Pekáreň"),
        ("Ján Vzorový", "Ján Vzorový"),
    ],
)
def test_short_shop_name(name: str, short: str) -> None:
    assert short_shop_name(name) == short
