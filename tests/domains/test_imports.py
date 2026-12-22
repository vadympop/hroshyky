import datetime
from dataclasses import replace
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hroshyky.domains.bills.enums import BillSource, Unit
from hroshyky.domains.bills.models import Bill, BillItem
from hroshyky.domains.categories.enums import DefaultCategory
from hroshyky.domains.imports.exceptions import NoExchangeRateError
from hroshyky.domains.imports.workbook import Workbook, read_workbook
from hroshyky.domains.services import Services
from hroshyky.domains.transactions.models import Transaction
from hroshyky.domains.users.models import User
from hroshyky.domains.wallets.enums import Currency, WalletType
from hroshyky.domains.wallets.exceptions import WalletArchivedError, WalletNotFoundError
from hroshyky.domains.wallets.models import Wallet
from tests.conftest import register
from tests.spreadsheet import OTHER, PURCHASES, Cell, day, spreadsheet

ROWS = 8


@pytest.fixture
def book() -> Workbook:
    return read_workbook(spreadsheet())


async def add_wallet(
    services: Services, user: User, name: str, currency: Currency = Currency.EUR
) -> Wallet:
    return await services.wallets.create(
        user.id,
        name=name,
        type=WalletType.CARD,
        currency=currency,
        opening_balance=Decimal(100),
    )


async def run(services: Services, user: User, book: Workbook) -> tuple[Wallet, Wallet]:
    """Import into a euro wallet, with `моно` as a hryvnia one."""
    euros = await add_wallet(services, user, "Tatra")
    hryvnias = await add_wallet(services, user, "Mono", Currency.UAH)
    count = await services.imports.run(user.id, book, {None: euros.id, "моно": hryvnias.id})
    assert count == ROWS
    return euros, hryvnias


async def saved(services: Services, user: User) -> list[Transaction]:
    """Oldest first."""
    return (await services.transactions.list_latest(user.id, 1000))[::-1]


async def test_purchases_become_expenses_with_a_bill(
    services: Services, user: User, book: Workbook
) -> None:
    euros, _ = await run(services, user, book)

    [purchase] = [
        t for t in await saved(services, user) if t.note == "Kaufland" and t.date.day == 3
    ]
    assert (purchase.total, purchase.entries[0].wallet) == (Decimal("3.65"), euros)
    assert purchase.category
    assert purchase.category.code is DefaultCategory.GROCERIES
    bill = purchase.bill
    assert bill
    assert (bill.source, bill.shop, bill.total) == (BillSource.EXCEL, "Kaufland", Decimal("3.65"))
    milk, cheese = bill.items
    # The milk is in the category of the purchase itself.
    assert (milk.name, milk.unit, milk.category) == ("Молоко", Unit.PIECE, None)
    assert (cheese.quantity, cheese.unit) == (Decimal("0.215"), Unit.KILOGRAM)
    assert cheese.category
    assert cheese.category.code is DefaultCategory.DAIRY


async def test_other_expenses_have_no_bill(services: Services, user: User, book: Workbook) -> None:
    _, hryvnias = await run(services, user, book)

    [lunch] = [t for t in await saved(services, user) if (t.note or "").startswith("Обід")]
    assert (lunch.bill, lunch.date) == (None, datetime.date(2025, 3, 7))
    # The amount in hryvnias that the file gives, not one converted from euros.
    assert (lunch.entries[0].wallet, lunch.total) == (hryvnias, Decimal(450))
    # And worth as many euros as the file says, whatever the official rate was.
    euros = lunch.entries[0].euros
    assert euros
    assert round(euros, 2) == Decimal("-10.00")


async def test_balances_stay(services: Services, user: User, book: Workbook) -> None:
    euros, hryvnias = await run(services, user, book)
    now = {euros.id: Decimal(100), hryvnias.id: Decimal(100)}

    assert await services.wallets.balances(user.id) == now
    assert euros.opening_balance == Decimal("115.95")

    assert await services.imports.undo(user.id) == ROWS

    assert await services.wallets.balances(user.id) == now
    assert (euros.opening_balance, hryvnias.opening_balance) == (Decimal(100), Decimal(100))


async def test_nothing_is_imported_twice(services: Services, user: User, book: Workbook) -> None:
    euros, hryvnias = await run(services, user, book)
    wallets = {None: euros.id, "моно": hryvnias.id}
    [first, *_] = await saved(services, user)
    await services.transactions.delete(user.id, first.id)

    # What the user has deleted does not come back either.
    assert await services.imports.run(user.id, book, wallets) == 0
    assert (await services.imports.without_imported(user.id, book)).months == ()
    more: list[list[Cell]] = [
        *PURCHASES,
        [day(6), "Чай", "Продукти", 1.0, 2.0, 2.0, None, "Кауф"],
    ]
    assert await services.imports.run(user.id, read_workbook(spreadsheet(more)), wallets) == 1
    assert len(await saved(services, user)) == ROWS


async def test_undo_deletes_only_what_was_imported(
    services: Services,
    user: User,
    book: Workbook,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    euros, hryvnias = await run(services, user, book)
    mine = await services.transactions.add_expense(user.id, euros.id, Decimal(5), "Tea")
    other = await register(services, 2)
    theirs = await add_wallet(services, other, "Theirs")
    await services.imports.run(other.id, book, {None: theirs.id, "моно": theirs.id})

    assert await services.imports.undo(user.id) == ROWS

    assert not await services.imports.is_started(user.id)
    assert await services.imports.is_started(other.id)
    async with session_factory() as session:
        fresh = Services.from_session(session)
        assert [t.id for t in await saved(fresh, user)] == [mine.id]
        assert len(await saved(fresh, other)) == ROWS
        for model in (Bill, BillItem):
            count = select(func.count()).select_from(model).where(model.user_id == user.id)
            assert await session.scalar(count) == 0
    # And the file can be imported again.
    wallets = {None: euros.id, "моно": hryvnias.id}
    assert await services.imports.run(user.id, book, wallets) == ROWS


async def test_undo_after_a_correction_keeps_the_balances(
    services: Services, user: User, book: Workbook
) -> None:
    await run(services, user, book)
    cash = await add_wallet(services, user, "Cash")
    [first, *_] = await saved(services, user)
    await services.transactions.set_wallet(user.id, first.id, cash.id)
    before = await services.wallets.balances(user.id)

    await services.imports.undo(user.id)

    assert await services.wallets.balances(user.id) == before


async def test_rate_of_the_closest_month(services: Services, user: User) -> None:
    hryvnias = await add_wallet(services, user, "Mono", Currency.UAH)
    wallets: dict[str | None, int] = {None: hryvnias.id}
    # Only the heading of the table and one expense, so no rate.
    [month] = read_workbook(spreadsheet([], OTHER[4:7])).months
    with pytest.raises(NoExchangeRateError):
        await services.imports.run(user.id, Workbook((month,), (), 0), wallets)
    near = replace(month, first_day=datetime.date(2025, 4, 1), rate=Decimal(45), expenses=())
    far = replace(month, first_day=datetime.date(2025, 1, 1), rate=Decimal(99), expenses=())

    await services.imports.run(user.id, Workbook((far, month, near), (), 0), wallets)

    [ticket] = await saved(services, user)
    assert ticket.total == Decimal(90)


async def test_wallets_must_be_usable(services: Services, user: User, book: Workbook) -> None:
    euros = await add_wallet(services, user, "Tatra")
    stranger = await register(services, 2)
    theirs = await add_wallet(services, stranger, "Theirs")

    incomplete: dict[str | None, int] = {None: euros.id}
    for wallets in (incomplete, {None: euros.id, "моно": theirs.id}):
        with pytest.raises(WalletNotFoundError):
            await services.imports.run(user.id, book, wallets)
    await services.wallets.archive(user.id, euros.id)
    with pytest.raises(WalletArchivedError):
        await services.imports.run(user.id, book, {None: euros.id, "моно": euros.id})
    assert not await services.imports.is_started(user.id)


async def test_an_import_does_not_change_the_defaults(
    services: Services, user: User, book: Workbook
) -> None:
    """The wallet and the category of a new expense still come from the latest day."""
    euros = await add_wallet(services, user, "Tatra")
    old = await add_wallet(services, user, "Old")
    ticket = await services.transactions.add_expense(user.id, euros.id, Decimal(1), "Квиток")
    leisure = next(
        parent
        for parent, _ in await services.categories.get_tree(user.id)
        if parent.code is DefaultCategory.LEISURE
    )
    await services.transactions.set_category(user.id, ticket.id, leisure.id)

    await services.imports.run(user.id, book, {None: old.id, "моно": old.id})

    assert await services.transactions.default_wallet(user.id) == euros
    again = await services.transactions.add_expense(user.id, euros.id, Decimal(1), "Квиток")
    assert again.category == leisure
