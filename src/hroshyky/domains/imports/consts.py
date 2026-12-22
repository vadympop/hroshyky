"""What the owner's old spreadsheet looks like."""

from datetime import timedelta
from decimal import Decimal
from typing import Final

from hroshyky.domains.categories.enums import DefaultCategory as C

MAX_FILE_SIZE: Final[int] = 5 * 1024 * 1024
# A small archive can unpack into gigabytes.
MAX_UNPACKED_SIZE: Final[int] = 50 * 1024 * 1024
MAX_ROWS: Final[int] = 5000
COLUMNS: Final[int] = 14
FIRST_ROW: Final[int] = 3

# The total written by hand can differ a little from the sum of the items.
SAME_PURCHASE: Final[Decimal] = Decimal("0.25")
# A date further from the month of its sheet is a typing mistake.
NEARBY: Final[timedelta] = timedelta(days=62)

MONTHS: Final[tuple[str, ...]] = (
    "січень", "лютий", "березень", "квітень", "травень", "червень",
    "липень", "серпень", "вересень", "жовтень", "листопад", "грудень",
)  # fmt: skip
WALLETS: Final[dict[str, str]] = {
    "татра": "татра",
    "моно": "моно",
    "пумб": "пумб",
    "єврова": "єврова",
    "єврову": "єврова",
    "еврова": "єврова",
    "налік": "налік",
}

# The category column of the purchases.
FILE_CATEGORIES: Final[dict[str, C]] = {
    "продукти": C.GROCERIES,
    "крупи": C.GROCERIES,
    "заморожене": C.GROCERIES,
    "овочі": C.VEGETABLES,
    "фрукти": C.FRUIT,
    "м'ясо": C.MEAT_AND_FISH,
    "йогурти": C.DAIRY,
    "кайзерки": C.BREAD,
    "булочки": C.BREAD,
    "випічка": C.BREAD,
    "солодке": C.SWEETS,
    "дрогерія": C.DRUGSTORE,
    "прибирання": C.HOUSEHOLD,
    "додому": C.HOUSEHOLD,
    "інше": C.OTHER,
}

SHOPS: Final[dict[str, str]] = {
    "кауф": "Kaufland",
    "лідл": "Lidl",
    "біла": "Billa",
    "теско": "Tesco",
    "терно": "Terno",
    "дм": "dm",
    "пепко": "Pepco",
    "ікеа": "IKEA",
}
