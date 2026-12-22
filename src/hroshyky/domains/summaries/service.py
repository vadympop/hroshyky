import datetime
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal

from hroshyky.domains.categories.models import Category
from hroshyky.domains.categories.repository import CategoriesRepository
from hroshyky.domains.transactions.enums import TransactionType
from hroshyky.domains.transactions.models import Transaction
from hroshyky.domains.transactions.repository import TransactionsRepository
from hroshyky.domains.transactions.service import today
from hroshyky.domains.wallets.enums import Currency


@dataclass(frozen=True, slots=True)
class Period:
    """Days of one month, from its first day."""

    last: datetime.date

    @property
    def first(self) -> datetime.date:
        return self.last.replace(day=1)

    @property
    def is_whole_month(self) -> bool:
        return (self.last + datetime.timedelta(days=1)).day == 1


@dataclass(frozen=True, slots=True)
class Summary:
    """The money of a month, in euros and not rounded.

    Transfers and balance corrections are neither spent nor received.
    """

    period: Period
    spent: Decimal
    received: Decimal
    # Spending by top-level category, the largest first. `None` is for expenses without one.
    categories: list[tuple[Category | None, Decimal]]
    # The month before: all of it, or as many days as `period` has if that is not over yet.
    previous: Period
    previous_spent: Decimal
    # Expenses and income that are not counted above, because their rate is not known yet.
    without_rate: dict[Currency, Decimal]
    has_other_currencies: bool
    has_older: bool
    has_newer: bool


class SummariesService:
    def __init__(
        self, transactions: TransactionsRepository, categories: CategoriesRepository
    ) -> None:
        self._transactions = transactions
        self._categories = categories

    async def month(self, user_id: int, day: datetime.date) -> Summary:
        """The month that `day` is in. The current month ends today."""
        now = today()
        period = Period(min(_last_day(day), now))
        end = _last_day(period.first - datetime.timedelta(days=1))
        if not period.is_whole_month:
            end = end.replace(day=min(end.day, period.last.day))
        previous = Period(end)

        found = await self._transactions.list_between(user_id, period.first, period.last)
        before = await self._transactions.list_between(user_id, previous.first, previous.last)
        oldest = await self._transactions.first_date(user_id)
        parents = await self._parents(user_id)

        expenses = [t for t in found if t.type is TransactionType.EXPENSE]
        income = [t for t in found if t.type is TransactionType.INCOME]
        return Summary(
            period=period,
            spent=-_euros(expenses),
            received=_euros(income),
            categories=_by_category(expenses, parents),
            previous=previous,
            previous_spent=-_euros(t for t in before if t.type is TransactionType.EXPENSE),
            without_rate=_without_rate([*expenses, *income]),
            has_other_currencies=any(
                t.currency is not Currency.EUR for t in (*expenses, *income, *before)
            ),
            has_older=oldest is not None and oldest < period.first,
            has_newer=period.last < now.replace(day=1),
        )

    async def _parents(self, user_id: int) -> dict[int, Category]:
        """The top-level category of each category, by ID."""
        categories = {c.id: c for c in await self._categories.get_many(user_id)}
        return {c.id: categories[c.parent_id] if c.parent_id else c for c in categories.values()}


def _last_day(day: datetime.date) -> datetime.date:
    next_month = day.replace(day=28) + datetime.timedelta(days=4)
    return next_month - datetime.timedelta(days=next_month.day)


def _value(transaction: Transaction) -> Decimal | None:
    """In euros. All entries of an expense have one currency and one day, so one rate too."""
    values = [entry.euros for entry in transaction.entries]
    known = [value for value in values if value is not None]
    return sum(known, Decimal(0)) if len(known) == len(values) else None


def _euros(transactions: Iterable[Transaction]) -> Decimal:
    return sum((_value(t) or Decimal(0) for t in transactions), Decimal(0))


def _without_rate(transactions: Iterable[Transaction]) -> dict[Currency, Decimal]:
    totals: defaultdict[Currency, Decimal] = defaultdict(Decimal)
    for transaction in transactions:
        if _value(transaction) is None:
            totals[transaction.currency] += transaction.total
    return dict(totals)


def _by_category(
    expenses: Iterable[Transaction], parents: Mapping[int, Category]
) -> list[tuple[Category | None, Decimal]]:
    totals: defaultdict[int | None, Decimal] = defaultdict(Decimal)
    for expense in expenses:
        spent = -(_value(expense) or Decimal(0))
        for category_id, share in _shares(expense).items():
            totals[parents[category_id].id if category_id else None] += spent * share
    return sorted(
        ((parents[id_] if id_ else None, total) for id_, total in totals.items() if total),
        key=lambda row: row[1],
        reverse=True,
    )


def _shares(expense: Transaction) -> dict[int | None, Decimal]:
    """How an expense divides between categories, by category ID. The parts add up to one.

    They are parts and not amounts, because the user can correct the amount, or pay a receipt in
    euros from a wallet in hryvnias.
    """
    shares: defaultdict[int | None, Decimal] = defaultdict(Decimal)
    if expense.bill and expense.bill.total:
        for item in expense.bill.items:
            if item.category_id:
                shares[item.category_id] += item.total / expense.bill.total
    shares[expense.category_id] += 1 - sum(shares.values())
    return dict(shares)
