"""What the QR code of an eKasa receipt says, and what eKasa answers about it."""

import datetime
import re
from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from hroshyky.domains.bills.enums import ItemType, Unit
from hroshyky.domains.bills.models import NAME_MAX_LENGTH
from hroshyky.domains.transactions.service import TIMEZONE

CENT = Decimal("0.01")

# The first character is a letter, but people also type a zero or the Cyrillic letter.
_ONLINE = re.compile(r"(?<!\w)[OО0][-‐‑–—]\s?([0-9A-F]{32})(?!\w)", re.IGNORECASE)
_OFFLINE = re.compile(
    r"(?<!\w)(?P<okp>[0-9A-F]{8}(?:-[0-9A-F]{8}){4}):(?P<register>[0-9]{16,17})"
    r":(?P<time>[0-9]{12}):(?P<number>[0-9]{1,10}):(?P<total>-?[0-9]{1,10}(?:\.[0-9]{1,2})?)(?!\w)",
    re.IGNORECASE,
)
_ITEM_TYPES = {
    "K": ItemType.SALE,
    "Z": ItemType.DISCOUNT,
    "V": ItemType.RETURN,
    "VO": ItemType.DEPOSIT_RETURN,
    "VP": ItemType.VOUCHER,
}
_LEGAL_FORM = re.compile(
    r",?\s*(?:spol\.\s*s\s*r\.\s*o\.?|s\.\s*r\.\s*o\.?|a\.\s*s\.?|v\.\s*o\.\s*s\.?|k\.\s*s\.?)$",
    re.IGNORECASE,
)
_COUNTRY = re.compile(r"[\s,-]+(?:Slovenská republika|Slovensko|Slovakia|SR)$", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class ReceiptCode:
    """The content of the QR code, which names one receipt.

    Usually it is the ID that eKasa gave to the receipt. A till without a connection prints what
    it knows itself instead: a check code, its own number, the time, the number of the receipt
    and the total.
    """

    text: str
    # What to ask eKasa for.
    query: dict[str, str]
    # Only an offline receipt says these.
    date: datetime.date | None = None
    total: Decimal | None = None

    @classmethod
    def find(cls, text: str) -> ReceiptCode | None:
        """Find a code in a text, which a person or a scanner app may have written."""
        if match := _ONLINE.search(text):
            receipt_id = f"O-{match[1].upper()}"
            return cls(receipt_id, {"receiptId": receipt_id})
        if match := _OFFLINE.search(text):
            try:
                issued_at = datetime.datetime.strptime(match["time"], "%y%m%d%H%M%S")
            except ValueError:
                return None
            query = {
                "okp": match["okp"].upper(),
                "cashRegisterCode": match["register"],
                "issueDateFormatted": f"{issued_at:%d.%m.%Y %H:%M:%S}",
                "receiptNumber": match["number"],
                "totalAmount": match["total"],
            }
            return cls(match[0].upper(), query, issued_at.date(), Decimal(match["total"]))
        return None


@dataclass(frozen=True, slots=True)
class ReceiptItem:
    type: ItemType
    name: str
    quantity: Decimal
    unit: Unit
    total: Decimal
    vat_rate: Decimal | None
    discount: Decimal = Decimal(0)


@dataclass(frozen=True, slots=True)
class Receipt:
    shop: str
    issued_at: datetime.datetime
    total: Decimal
    items: tuple[ReceiptItem, ...]

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> Receipt:
        """Raise `ValueError` if eKasa has changed its format."""
        data = _Payload.model_validate(payload)
        issued_at = datetime.datetime.strptime(data.issue_date, "%d.%m.%Y %H:%M:%S")
        return cls(
            shop=short_shop_name(data.organization.name),
            issued_at=issued_at.replace(tzinfo=TIMEZONE),
            total=data.total_price.quantize(CENT),
            items=_with_discounts([_item(item) for item in data.items or []]),
        )


def short_shop_name(name: str) -> str:
    """`Lidl Slovenská republika, s.r.o.` is simply `Lidl`."""
    name = " ".join(name.split())
    short = _COUNTRY.sub("", _LEGAL_FORM.sub("", name))
    return (short or name)[:NAME_MAX_LENGTH]


class _Data(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, hide_input_in_errors=True)


class _Item(_Data):
    name: str
    item_type: str
    quantity: Decimal
    price: Decimal
    vat_rate: Decimal | None = None


class _Organization(_Data):
    name: str


class _Payload(_Data):
    issue_date: str
    total_price: Decimal
    organization: _Organization
    # A receipt for a paid invoice has none.
    items: list[_Item] | None = None


def _item(item: _Item) -> ReceiptItem:
    # Names are padded with spaces to a fixed length.
    name = " ".join(item.name.split())[:NAME_MAX_LENGTH]
    return ReceiptItem(
        type=_ITEM_TYPES.get(item.item_type, ItemType.OTHER),
        name=name,
        quantity=item.quantity,
        # eKasa does not say the unit, but only things sold by weight have a fraction.
        unit=Unit.PIECE if item.quantity == item.quantity.to_integral_value() else Unit.KILOGRAM,
        # The price is already that of the whole line, not of one piece.
        total=item.price.quantize(CENT),
        vat_rate=item.vat_rate,
    )


def _with_discounts(lines: list[ReceiptItem]) -> tuple[ReceiptItem, ...]:
    """Take each discount off the item printed above it, which it belongs to.

    One that cannot belong there, because the tax rate is another or the item is cheaper than
    the discount, stays a line of its own.
    """
    items: list[ReceiptItem] = []
    for line in lines:
        above = items[-1] if items else None
        if (
            line.type is ItemType.DISCOUNT
            and above is not None
            and above.type is ItemType.SALE
            and above.vat_rate == line.vat_rate
            and above.total + line.total >= 0 >= line.total
        ):
            items[-1] = replace(
                above, total=above.total + line.total, discount=above.discount - line.total
            )
        else:
            items.append(line)
    return tuple(items)
