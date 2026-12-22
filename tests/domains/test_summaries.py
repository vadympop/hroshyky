import datetime
from decimal import Decimal

import pytest

from hroshyky.domains.bills.receipt import ReceiptCode
from hroshyky.domains.categories.enums import DefaultCategory as C
from hroshyky.domains.services import Services
from hroshyky.domains.summaries import service as module
from hroshyky.domains.summaries.service import Summary
from hroshyky.domains.transactions.models import Transaction
from hroshyky.domains.users.models import User
from hroshyky.domains.wallets.enums import Currency
from hroshyky.domains.wallets.models import Wallet
from tests.conftest import register
from tests.domains.test_transactions import add_wallet
from tests.rates import FakeNbu
from tests.receipts import RECEIPT_ID, FakeEkasa, payload

TODAY = datetime.date(2026, 3, 30)


@pytest.fixture(autouse=True)
def calendar(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(module, "today", lambda: TODAY)


@pytest.fixture
async def wallet(services: Services, user: User) -> Wallet:
    return await add_wallet(services, user, balance="1000")


async def spend(
    services: Services, wallet: Wallet, amount: str, date: str, category: C | None = None
) -> Transaction:
    expense = await services.transactions.add_expense(wallet.user_id, wallet.id, Decimal(amount))
    day = datetime.date.fromisoformat(date)
    await services.transactions.set_date(wallet.user_id, expense.id, day)
    if category:
        category_id = await find(services, wallet.user_id, category)
        await services.transactions.set_category(wallet.user_id, expense.id, category_id)
    return expense


async def find(services: Services, user_id: int, code: C) -> int:
    tree = await services.categories.get_tree(user_id)
    return next(c.id for parent, rest in tree for c in (parent, *rest) if c.code is code)


def categories(summary: Summary) -> dict[C | None, Decimal]:
    return {
        category.code if category else None: round(total, 2)
        for category, total in summary.categories
    }


async def test_only_expenses_are_spent(services: Services, user: User, wallet: Wallet) -> None:
    cash = await add_wallet(services, user, "Cash")
    await spend(services, wallet, "10", "2026-03-01")
    income = await services.transactions.add_income(user.id, wallet.id, Decimal(900))
    transfer = await services.transactions.transfer(user.id, wallet.id, cash.id, Decimal(50))
    correction = await services.transactions.adjust_balance(user.id, cash.id, Decimal(1))
    assert correction
    for transaction in (income, transfer, correction):
        await services.transactions.set_date(user.id, transaction.id, TODAY)

    summary = await services.summaries.month(user.id, TODAY)

    assert summary.spent == 10
    assert summary.received == 900
    assert not summary.has_other_currencies


async def test_small_categories_count_for_their_parents(
    services: Services, user: User, wallet: Wallet
) -> None:
    await spend(services, wallet, "1", "2026-03-01")
    await spend(services, wallet, "2", "2026-03-02", C.FRUIT)
    await spend(services, wallet, "3", "2026-03-03", C.GROCERIES)
    await spend(services, wallet, "9", "2026-03-04", C.CLOTHES)

    summary = await services.summaries.month(user.id, TODAY)

    assert list(categories(summary)) == [C.CLOTHES, C.GROCERIES, None]
    assert list(categories(summary).values()) == [9, 5, 1]


async def test_the_current_month_is_compared_with_the_same_days(
    services: Services, user: User, wallet: Wallet
) -> None:
    await spend(services, wallet, "1", "2026-01-31")
    await spend(services, wallet, "2", "2026-02-01")
    await spend(services, wallet, "4", "2026-02-28")
    await spend(services, wallet, "8", "2026-03-30")

    summary = await services.summaries.month(user.id, TODAY)

    assert (summary.period.first, summary.period.last) == (datetime.date(2026, 3, 1), TODAY)
    # February is shorter than 30 days.
    assert summary.previous.last == datetime.date(2026, 2, 28)
    assert summary.previous_spent == 6
    assert (summary.has_older, summary.has_newer) == (True, False)


async def test_the_same_days_leave_out_the_rest(
    services: Services, user: User, wallet: Wallet, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(module, "today", lambda: datetime.date(2026, 3, 5))
    await spend(services, wallet, "2", "2026-02-05")
    await spend(services, wallet, "4", "2026-02-06")

    summary = await services.summaries.month(user.id, datetime.date(2026, 3, 5))

    assert summary.previous.last == datetime.date(2026, 2, 5)
    assert summary.previous_spent == 2


async def test_a_past_month_is_compared_with_a_whole_one(
    services: Services, user: User, wallet: Wallet
) -> None:
    await spend(services, wallet, "1", "2026-01-31")
    await spend(services, wallet, "2", "2026-02-28")

    summary = await services.summaries.month(user.id, datetime.date(2026, 2, 10))

    assert summary.spent == 2
    assert summary.previous_spent == 1
    assert summary.period.is_whole_month
    assert summary.previous.is_whole_month
    assert (summary.has_older, summary.has_newer) == (True, True)
    first = await services.summaries.month(user.id, datetime.date(2026, 1, 1))
    assert not first.has_older


async def test_items_have_their_own_categories(
    services: Services, user: User, wallet: Wallet, ekasa: FakeEkasa
) -> None:
    code = ReceiptCode.find(RECEIPT_ID)
    assert code
    ekasa.receipts[code.text] = payload(("K", "Rožok", 1, 6), ("K", "Šampón", 1, 4))
    expense = (await services.bills.scan(user.id, code)).transaction
    assert expense
    assert expense.bill
    await services.transactions.set_date(user.id, expense.id, TODAY)
    await services.transactions.set_category(
        user.id, expense.id, await find(services, user.id, C.GROCERIES)
    )
    expense.bill.items[1].category_id = await find(services, user.id, C.DRUGSTORE)

    summary = await services.summaries.month(user.id, TODAY)
    assert categories(summary) == {C.GROCERIES: Decimal(6), C.DRUGSTORE: Decimal(4)}

    # The corrected amount divides like the receipt.
    await services.transactions.set_amount(user.id, expense.id, Decimal(20))
    summary = await services.summaries.month(user.id, TODAY)
    assert categories(summary) == {C.GROCERIES: Decimal(12), C.DRUGSTORE: Decimal(8)}


async def test_hryvnias_count_in_euros(
    services: Services, user: User, wallet: Wallet, nbu: FakeNbu
) -> None:
    hryvnias = await add_wallet(services, user, "Mono", currency=Currency.UAH)
    await spend(services, wallet, "10", "2026-03-01")
    await spend(services, hryvnias, "100", "2026-03-02")

    summary = await services.summaries.month(user.id, TODAY)
    assert summary.spent == 10
    assert summary.without_rate == {Currency.UAH: Decimal(100)}

    nbu.rates = {datetime.date(2026, 3, 2): Decimal(50)}
    await services.rates.fill_missing()
    for transaction in await services.transactions.list_latest(user.id, 10):
        await services.rates._rates._session.refresh(transaction.entries[0])

    summary = await services.summaries.month(user.id, TODAY)
    assert summary.spent == 12
    assert not summary.without_rate
    assert summary.has_other_currencies


async def test_users_do_not_see_each_other(services: Services, user: User, wallet: Wallet) -> None:
    stranger = await register(services, 2)
    await spend(services, wallet, "10", "2026-03-01")

    summary = await services.summaries.month(stranger.id, TODAY)

    assert not (summary.spent or summary.received or summary.categories)
    assert not summary.has_older


async def test_the_future_is_the_current_month(services: Services, user: User) -> None:
    summary = await services.summaries.month(user.id, datetime.date(2027, 1, 1))

    assert summary.period.last == TODAY
