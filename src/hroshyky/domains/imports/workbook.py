"""Reads the spreadsheet in which expenses were kept before the bot.

Each sheet is a month. Columns A to H list what was bought, one item in a row. Columns J to N have,
from top to bottom, the laundry, the totals, other expenses and sometimes income. Every filled cell
is either read, known to be a total or a heading, or reported in `Workbook.review`.
"""

import datetime
import hashlib
import io
import re
import zipfile
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from enum import Enum, StrEnum, auto
from operator import itemgetter

import openpyxl

from hroshyky.domains.categories.enums import DefaultCategory
from hroshyky.domains.imports.exceptions import UnreadableFileError
from hroshyky.domains.imports.guesses import FILE_CATEGORIES, SHOPS, category_of

MAX_FILE_SIZE = 5 * 1024 * 1024
# A small archive can unpack into gigabytes.
_MAX_UNPACKED_SIZE = 50 * 1024 * 1024
_MAX_ROWS = 5000
_COLUMNS = 14
_FIRST_ROW = 3
_CENT = Decimal("0.01")
# The total written by hand can differ a little from the sum of the items.
_SAME_PURCHASE = Decimal("0.25")

# A date further from the month of its sheet is a typing mistake.
_NEARBY = datetime.timedelta(days=62)

_MONTHS = (
    "січень", "лютий", "березень", "квітень", "травень", "червень",
    "липень", "серпень", "вересень", "жовтень", "листопад", "грудень",
)  # fmt: skip
_WALLETS = {
    "татра": "татра",
    "моно": "моно",
    "пумб": "пумб",
    "єврова": "єврова",
    "єврову": "єврова",
    "еврова": "єврова",
    "налік": "налік",
}
_WALLET_WORD = re.compile(rf"\b(?:{'|'.join(_WALLETS)})\b", re.IGNORECASE)
_TITLE = re.compile(r"Витрати\s+(\d{4})\s+(\S+)", re.IGNORECASE)
_PAID_FROM = re.compile(rf"Оплачено через ({_WALLET_WORD.pattern}):?", re.IGNORECASE)
_HRYVNIAS = re.compile(r"(\d[\d ]*)\s*грн", re.IGNORECASE)

type Value = object


class ReviewReason(StrEnum):
    NOT_READ = "not_read"
    # The list of other expenses repeats the total of a purchase that has its items in the file.
    REPEATED = "repeated"
    # The day and the month changed places, which moved the row to another month. It is imported.
    DATE_SWAPPED = "date_swapped"


@dataclass(frozen=True, slots=True)
class Review:
    """Something the user should look at."""

    reason: ReviewReason
    sheet: str
    cells: tuple[str, ...]
    text: str


@dataclass(frozen=True, slots=True)
class Item:
    name: str
    category: DefaultCategory | None
    quantity: Decimal
    total: Decimal


@dataclass(frozen=True, slots=True)
class Purchase:
    """Everything bought in one shop on one day."""

    key: str
    date: datetime.date
    shop: str
    # What the file calls the wallet, or `None` if it does not say.
    wallet: str | None
    items: tuple[Item, ...]

    @property
    def amount(self) -> Decimal:
        return sum((item.total for item in self.items), Decimal(0))


@dataclass(frozen=True, slots=True)
class Expense:
    key: str
    date: datetime.date
    note: str
    category: DefaultCategory | None
    wallet: str | None
    amount: Decimal
    # What was paid, when the file says it in hryvnias too.
    hryvnias: Decimal | None = None


@dataclass(frozen=True, slots=True)
class Month:
    sheet: str
    first_day: datetime.date
    # Hryvnias for one euro.
    rate: Decimal | None
    purchases: tuple[Purchase, ...]
    expenses: tuple[Expense, ...]

    @property
    def total(self) -> Decimal:
        return sum((record.amount for record in self.records), Decimal(0))

    @property
    def records(self) -> tuple[Purchase | Expense, ...]:
        return (*self.purchases, *self.expenses)


@dataclass(frozen=True, slots=True)
class Workbook:
    """Amounts are in euros."""

    months: tuple[Month, ...]
    review: tuple[Review, ...]
    # Rows with money that came in. They are not expenses, so they are only counted.
    income_rows: int


def read_workbook(content: bytes) -> Workbook:
    sheets = [_SheetReader(title, rows) for title, rows in _load(content)]
    known = [sheet for sheet in sheets if sheet.first_day]
    if not known:
        raise UnreadableFileError
    months = [sheet.read() for sheet in known]
    return Workbook(
        months=tuple(months),
        review=tuple(review for sheet in sheets for review in sheet.reviews()),
        income_rows=sum(sheet.income_rows for sheet in sheets),
    )


def _load(content: bytes) -> list[tuple[str, list[tuple[Value, ...]]]]:
    """The titles of the sheets and the values in them. Formulas come as their last result."""
    if len(content) > MAX_FILE_SIZE:
        raise UnreadableFileError
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            if sum(file.file_size for file in archive.infolist()) > _MAX_UNPACKED_SIZE:
                raise UnreadableFileError
        workbook = openpyxl.load_workbook(io.BytesIO(content), data_only=True)
        if any(sheet.max_row > _MAX_ROWS for sheet in workbook.worksheets):
            raise UnreadableFileError
        return [
            (sheet.title, list(sheet.iter_rows(max_col=_COLUMNS, values_only=True)))
            for sheet in workbook.worksheets
        ]
    except UnreadableFileError:
        raise
    except Exception as error:
        # A broken file makes openpyxl raise almost anything.
        raise UnreadableFileError from error


class _Section(Enum):
    """A part of the columns on the right."""

    NONE = auto()
    EXPENSES = auto()
    INCOME = auto()


@dataclass(slots=True)
class _SheetReader:
    title: str
    rows: list[tuple[Value, ...]]
    income_rows: int = 0
    first_day: datetime.date | None = field(init=False)
    _review: list[tuple[ReviewReason, str, str]] = field(default_factory=list)
    _names: Counter[str] = field(default_factory=Counter)

    def __post_init__(self) -> None:
        self.first_day = self._read_title()

    def read(self) -> Month:
        assert self.first_day  # noqa: S101 - sheets without a month are never read
        purchases = self._read_purchases()
        expenses = self._without_repeated(list(self._read_expenses(self.first_day)), purchases)
        return Month(
            sheet=self.title,
            first_day=self.first_day,
            rate=self._rate(),
            purchases=tuple(purchases),
            expenses=tuple(expenses),
        )

    def reviews(self) -> Iterator[Review]:
        """The same text in several cells makes one line."""
        cells: dict[tuple[ReviewReason, str], list[str]] = {}
        for reason, cell, text in self._review:
            cells.setdefault((reason, text), []).append(cell)
        for (reason, text), found in cells.items():
            yield Review(reason, self.title, tuple(found), text)

    def _read_title(self) -> datetime.date | None:
        title = _text(self.rows[0][0]) if self.rows else ""
        match = _TITLE.fullmatch(title)
        if match is None or match[2].casefold() not in _MONTHS:
            self._review.append((ReviewReason.NOT_READ, "A1", title or "…"))
            return None
        return datetime.date(int(match[1]), _MONTHS.index(match[2].casefold()) + 1, 1)

    # What was bought: columns A to H

    def _read_purchases(self) -> list[Purchase]:
        wallet: str | None = None
        items: dict[tuple[datetime.date, str, str | None], list[Item]] = {}
        for number, row in self._numbered():
            left = (*row[:6], row[7])
            date, name, category, quantity, _, total, shop = left
            # Notes next to the table, and the price in hryvnias, which the file never uses.
            for column, value in (("G", row[6]), ("I", row[8])):
                if _text(value):
                    self._not_read(f"{column}{number}", value)
            if not any(_text(value) for value in left):
                continue
            if paid_from := _PAID_FROM.fullmatch(_text(date)):
                wallet = _WALLETS[paid_from[1].casefold()]
                continue
            day, amount = self._date(f"A{number}", date, name), _money(total)
            if day is None or amount is None or not _text(name) or not _text(shop):
                self._not_read(f"A{number}", *left)
                continue
            shop_name = SHOPS.get(_text(shop).casefold(), _text(shop))
            items.setdefault((day, shop_name, wallet), []).append(
                Item(
                    name=_text(name),
                    category=FILE_CATEGORIES.get(_text(category).casefold()),
                    quantity=_number(quantity) or Decimal(1),
                    total=amount,
                )
            )
        return [
            Purchase(self._key("purchase", day, shop, paid), day, shop, paid, tuple(found))
            for (day, shop, paid), found in items.items()
        ]

    # Everything else: columns J to N

    def _read_expenses(self, first_day: datetime.date) -> Iterator[tuple[str, Expense]]:
        section = _Section.NONE
        day = first_day
        for number, row in self._numbered():
            date, name, amount, *notes = row[9:14]
            label = _text(date).casefold().rstrip(":")
            if not any(_text(value) for value in row[9:14]):
                continue
            if label in ("інше", "сума", "дата"):
                # Totals, the rate next to them, and the heading of a table.
                continue
            if label == "стірки":
                yield from self._read_laundry(number, name, notes[0], first_day)
            elif label == "інші витрати" or _text(name).casefold() == "з іншої карти":
                section, day = _Section.EXPENSES, first_day
            elif label == "надходження":
                section = _Section.INCOME
            elif label == "разом":
                section = _Section.NONE
            elif section is _Section.INCOME and _money(name):
                self.income_rows += 1
            elif (
                section is _Section.EXPENSES
                and _text(name)
                and (euros := _money(amount))
                and (found := day if date is None else self._date(f"J{number}", date, name))
            ):
                # A row without a date belongs to the day above it.
                day = found
                yield f"J{number}", self._expense(day, _text(name), euros, notes)
            else:
                if isinstance(date, str):
                    # A table with a heading of its own, which nobody has explained to us.
                    section = _Section.NONE
                self._not_read(f"J{number}", *row[9:14])

    def _read_laundry(
        self, number: int, count: Value, total: Value, first_day: datetime.date
    ) -> Iterator[tuple[str, Expense]]:
        times, amount = _number(count), _money(total)
        if times and amount:
            note = f"Стірки × {times.normalize():f}".replace(".", ",")
            key = self._key("laundry")
            yield (
                f"J{number}",
                Expense(key, first_day, note, category_of(note), None, amount),
            )

    def _expense(
        self, day: datetime.date, name: str, amount: Decimal, notes: Iterable[Value]
    ) -> Expense:
        texts = [_text(note) for note in notes if _text(note)]
        wallets = _WALLET_WORD.findall(" ".join(texts))
        hryvnias = _HRYVNIAS.search(" ".join(texts))
        # A note that only names the wallet has nothing more to say.
        details = ", ".join(text for text in texts if text.casefold() not in _WALLETS)
        # No date in the key: one that is filled in later must not make another expense.
        return Expense(
            key=self._key("expense", name.casefold(), amount),
            date=day,
            note=f"{name} ({details})" if details else name,
            category=category_of(name),
            wallet=_WALLETS[wallets[0].casefold()] if wallets else None,
            amount=amount,
            hryvnias=Decimal(hryvnias[1].replace(" ", "")) if hryvnias else None,
        )

    def _without_repeated(
        self, expenses: list[tuple[str, Expense]], purchases: list[Purchase]
    ) -> list[Expense]:
        """Leave out the totals of purchases whose items are in the file.

        Such an expense has the wallet and the day of the purchase, and almost the same amount.
        """
        for purchase in purchases:
            similar = [
                (abs(purchase.amount - expense.amount), cell, expense)
                for cell, expense in expenses
                if purchase.wallet
                and (purchase.wallet, purchase.date) == (expense.wallet, expense.date)
            ]
            difference, cell, repeated = min(similar, key=itemgetter(0), default=(None, "", None))
            if repeated and difference is not None and difference <= _SAME_PURCHASE:
                expenses.remove((cell, repeated))
                text = f"{repeated.note}: {repeated.amount} €"
                self._review.append((ReviewReason.REPEATED, cell, text))
        return [expense for _, expense in expenses]

    def _rate(self) -> Decimal | None:
        for _, row in self._numbered():
            if _text(row[12]).casefold().startswith("середній курс"):
                return _number(row[13])
        return None

    # Helpers

    def _numbered(self) -> Iterator[tuple[int, tuple[Value, ...]]]:
        """Rows below the headings, with their numbers in Excel."""
        for number, row in enumerate(self.rows[_FIRST_ROW - 1 :], _FIRST_ROW):
            yield number, (*row, *[None] * (_COLUMNS - len(row)))

    def _not_read(self, cell: str, *values: Value) -> None:
        text = " · ".join(text for value in values if (text := _text(value)))
        self._review.append((ReviewReason.NOT_READ, cell, text))

    def _date(self, cell: str, value: Value, name: Value) -> datetime.date | None:
        if not isinstance(value, datetime.datetime):
            return None
        date = value.date()
        assert self.first_day  # noqa: S101
        month = (self.first_day.year, self.first_day.month)
        if (date.year, date.month) != month and (date.year, date.day) == month:
            swapped = datetime.date(date.year, date.day, date.month)
            text = f"{_text(name)}: {date:%d.%m.%Y} → {swapped:%d.%m.%Y}"
            self._review.append((ReviewReason.DATE_SWAPPED, cell, text))
            return swapped
        return date if abs(date - self.first_day) <= _NEARBY else None

    def _key(self, *parts: object) -> str:
        """Tells whether a row was imported before. Equal rows of a month are numbered."""
        text = "|".join(str(part) for part in (self.first_day, *parts))
        self._names[text] += 1
        return hashlib.sha256(f"{text}|{self._names[text]}".encode()).hexdigest()


def _text(value: Value) -> str:
    if isinstance(value, datetime.datetime):
        return f"{value:%d.%m.%Y}"
    if number := _number(value):
        return f"{number:f}"
    return "" if value is None else " ".join(str(value).split())


def _number(value: Value) -> Decimal | None:
    """Excel keeps numbers as floats, so noise far behind the point is cut off."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return Decimal(repr(value)).quantize(Decimal("0.000001")).normalize()


def _money(value: Value) -> Decimal | None:
    """An amount rounded to cents, or `None` if it is not one that can be spent."""
    number = _number(value)
    if number is None:
        return None
    amount = number.quantize(_CENT, ROUND_HALF_UP)
    return amount if amount > 0 else None
