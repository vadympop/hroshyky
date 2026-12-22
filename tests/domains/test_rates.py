import datetime
from datetime import timedelta
from decimal import Decimal

import pytest

from hroshyky.domains.rates.consts import MAX_RATE_AGE
from hroshyky.domains.services import Services
from hroshyky.domains.transactions.models import Transaction
from hroshyky.domains.transactions.service import today
from hroshyky.domains.users.models import User
from hroshyky.domains.wallets.enums import Currency
from tests.domains.test_transactions import add_wallet
from tests.rates import FakeNbu

YESTERDAY = today() - timedelta(days=1)


@pytest.fixture
async def expense(services: Services, user: User) -> Transaction:
    """600 hryvnias, today."""
    wallet = await add_wallet(services, user, "Mono", "1000", Currency.UAH)
    return await services.transactions.add_expense(user.id, wallet.id, Decimal(600))


async def rate(services: Services, transaction: Transaction) -> Decimal | None:
    """The rate in the database: the worker changes it behind the back of loaded objects."""
    entry = transaction.entries[0]
    await services.rates._rates._session.refresh(entry)
    return entry.eur_rate


async def test_hryvnias_get_the_rate_of_their_day(
    services: Services, user: User, expense: Transaction, nbu: FakeNbu
) -> None:
    nbu.rates = {YESTERDAY: Decimal(40), today(): Decimal("48.5")}
    assert expense.entries[0].euros is None

    assert await services.rates.fill_missing()

    assert await rate(services, expense) == Decimal("48.5")
    assert expense.entries[0].euros == Decimal(-600) / Decimal("48.5")
    assert nbu.questions == [(today() - MAX_RATE_AGE, today())]


async def test_the_bank_is_asked_once_for_a_day(
    services: Services, user: User, expense: Transaction, nbu: FakeNbu
) -> None:
    nbu.rates = {today(): Decimal(48)}
    await services.rates.fill_missing()
    wallet_id = expense.entries[0].wallet_id
    another = await services.transactions.add_expense(user.id, wallet_id, Decimal(5))

    assert await services.rates.fill_missing()

    assert await rate(services, another) == 48
    assert len(nbu.questions) == 1


async def test_euros_need_no_rate(services: Services, user: User, nbu: FakeNbu) -> None:
    wallet = await add_wallet(services, user)
    expense = await services.transactions.add_expense(user.id, wallet.id, Decimal(5))

    assert await services.rates.fill_missing()

    assert expense.entries[0].euros == -5
    assert nbu.questions == []


async def test_a_day_without_a_rate_takes_the_one_before(
    services: Services, expense: Transaction, nbu: FakeNbu
) -> None:
    nbu.rates = {
        YESTERDAY - timedelta(days=1): Decimal(47),
        YESTERDAY: Decimal(48),
    }

    assert await services.rates.fill_missing()

    assert await rate(services, expense) == 48


async def test_an_old_rate_is_not_used(
    services: Services, expense: Transaction, nbu: FakeNbu
) -> None:
    nbu.rates = {today() - MAX_RATE_AGE - timedelta(days=1): Decimal(47)}

    assert not await services.rates.fill_missing()

    assert await rate(services, expense) is None


async def test_the_bank_is_down(services: Services, expense: Transaction, nbu: FakeNbu) -> None:
    nbu.down = True

    assert not await services.rates.fill_missing()

    nbu.down = False
    nbu.rates = {today(): Decimal(48)}
    assert await services.rates.fill_missing()
    assert await rate(services, expense) == 48


async def test_another_day_has_another_rate(
    services: Services, user: User, expense: Transaction, nbu: FakeNbu
) -> None:
    nbu.rates = {YESTERDAY: Decimal(40), today(): Decimal(50)}
    await services.rates.fill_missing()
    await rate(services, expense)

    await services.transactions.set_date(user.id, expense.id, YESTERDAY)
    assert await rate(services, expense) is None

    await services.rates.fill_missing()
    assert await rate(services, expense) == 40


async def test_a_wallet_in_another_currency_drops_the_rate(
    services: Services, user: User, expense: Transaction, nbu: FakeNbu
) -> None:
    nbu.rates = {today(): Decimal(50)}
    await services.rates.fill_missing()
    await rate(services, expense)
    second = await add_wallet(services, user, "Pumb", currency=Currency.UAH)
    euros = await add_wallet(services, user, "Tatra")

    await services.transactions.set_wallet(user.id, expense.id, second.id)
    assert await rate(services, expense) == 50

    await services.transactions.set_wallet(user.id, expense.id, euros.id)
    assert await rate(services, expense) is None


async def test_all_parts_of_an_expense_have_one_rate(
    services: Services, user: User, expense: Transaction, nbu: FakeNbu
) -> None:
    nbu.rates = {today(): Decimal(50)}
    await services.rates.fill_missing()
    await rate(services, expense)
    second = await add_wallet(services, user, "Pumb", currency=Currency.UAH)

    await services.transactions.split(user.id, expense.id, second.id, Decimal(100))

    assert [entry.eur_rate for entry in expense.entries] == [50, 50]


async def test_a_new_rate_leaves_the_old_entries_alone(
    services: Services, user: User, expense: Transaction, nbu: FakeNbu
) -> None:
    nbu.rates = {today(): Decimal(50)}
    await services.rates.fill_missing()
    wallet_id = expense.entries[0].wallet_id
    other = await services.transactions.add_expense(user.id, wallet_id, Decimal(5))
    await services.transactions.set_date(user.id, other.id, datetime.date(2025, 1, 31))
    nbu.rates = {today(): Decimal(99), datetime.date(2025, 1, 31): Decimal(43)}

    assert await services.rates.fill_missing()

    assert await rate(services, expense) == 50
    assert await rate(services, other) == 43
