import datetime
from decimal import Decimal

import pytest
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hroshyky.domains.bills.enums import BillSource, ScanStatus
from hroshyky.domains.bills.exceptions import (
    EmptyReceiptError,
    LookupNotFoundError,
    NoEuroWalletError,
)
from hroshyky.domains.bills.models import ReceiptLookup
from hroshyky.domains.bills.receipt import ReceiptCode
from hroshyky.domains.bills.service import RETRY_DELAYS
from hroshyky.domains.services import Services
from hroshyky.domains.transactions.enums import TransactionType
from hroshyky.domains.transactions.service import today
from hroshyky.domains.users.models import User
from hroshyky.domains.wallets.enums import Currency
from hroshyky.domains.wallets.models import Wallet
from tests.conftest import register
from tests.domains.test_transactions import add_wallet, balance
from tests.receipts import OFFLINE, RECEIPT_ID, FakeEkasa, payload

Sessions = async_sessionmaker[AsyncSession]


def code(text: str = RECEIPT_ID) -> ReceiptCode:
    found = ReceiptCode.find(text)
    assert found
    return found


@pytest.fixture
async def wallet(services: Services, user: User) -> Wallet:
    return await add_wallet(services, user)


async def make_due(session_factory: Sessions) -> None:
    """Let the time until the next attempt pass."""
    async with session_factory() as session:
        now = datetime.datetime.now(datetime.UTC)
        await session.execute(update(ReceiptLookup).values(next_attempt_at=now))
        await session.commit()


async def retry(session_factory: Sessions) -> bool:
    """What the worker does, in a session of its own."""
    async with session_factory() as session:
        return await Services.from_session(session).bills.retry_next()


async def test_receipt_is_saved_with_its_items(
    services: Services, session_factory: Sessions, user: User, wallet: Wallet, ekasa: FakeEkasa
) -> None:
    ekasa.receipts[RECEIPT_ID] = payload()

    scan = await services.bills.scan(user.id, code())

    assert scan.status is ScanStatus.SAVED
    assert scan.transaction
    assert await balance(services, wallet) == Decimal("99.39")
    async with session_factory() as session:
        [saved] = await Services.from_session(session).transactions.list_latest(user.id, 10)
    assert (saved.type, saved.note, saved.date, saved.total) == (
        TransactionType.EXPENSE,
        "Lidl",
        datetime.date(2026, 4, 2),
        Decimal("0.61"),
    )
    assert saved.bill
    assert (saved.bill.source, saved.bill.shop, saved.bill.total) == (
        BillSource.EKASA,
        "Lidl",
        Decimal("0.61"),
    )
    assert [(item.name, item.quantity, item.total) for item in saved.bill.items] == [
        ("Rožok", 2, Decimal("0.26")),
        ("Mrkva", Decimal("0.35"), Decimal("0.35")),
    ]


async def test_the_same_receipt_is_saved_once(
    services: Services, user: User, wallet: Wallet, ekasa: FakeEkasa
) -> None:
    ekasa.receipts[RECEIPT_ID] = payload()
    first = await services.bills.scan(user.id, code())

    second = await services.bills.scan(user.id, code())

    assert second.status is ScanStatus.ALREADY_SAVED
    assert second.transaction is first.transaction
    assert ekasa.questions == 1
    # Somebody else can still have it: people share receipts.
    other = await register(services, 2)
    await add_wallet(services, other)
    assert (await services.bills.scan(other.id, code())).status is ScanStatus.SAVED


async def test_deleted_receipt_can_be_scanned_again(
    services: Services, user: User, wallet: Wallet, ekasa: FakeEkasa
) -> None:
    ekasa.receipts[RECEIPT_ID] = payload()
    scan = await services.bills.scan(user.id, code())
    assert scan.transaction
    await services.transactions.delete(user.id, scan.transaction.id)

    assert (await services.bills.scan(user.id, code())).status is ScanStatus.SAVED


async def test_returned_goods_bring_money_back(
    services: Services, user: User, wallet: Wallet, ekasa: FakeEkasa
) -> None:
    ekasa.receipts[RECEIPT_ID] = payload(("V", "Lampa", 1, -10))

    scan = await services.bills.scan(user.id, code())

    assert scan.transaction
    assert scan.transaction.type is TransactionType.INCOME
    assert await balance(services, wallet) == 110


async def test_receipt_for_nothing(
    services: Services, user: User, wallet: Wallet, ekasa: FakeEkasa
) -> None:
    ekasa.receipts[RECEIPT_ID] = payload(("K", "Lampa", 1, 10), ("VP", "Poukaz", 1, -10))

    with pytest.raises(EmptyReceiptError):
        await services.bills.scan(user.id, code())


async def test_a_wallet_in_euros_is_needed(
    services: Services, user: User, ekasa: FakeEkasa
) -> None:
    await add_wallet(services, user, "Mono", currency=Currency.UAH)

    with pytest.raises(NoEuroWalletError):
        await services.bills.scan(user.id, code())
    assert ekasa.questions == 0


@pytest.mark.parametrize("down", [False, True])
async def test_worker_finds_the_receipt_later(
    services: Services,
    session_factory: Sessions,
    user: User,
    wallet: Wallet,
    ekasa: FakeEkasa,
    down: bool,
) -> None:
    ekasa.down = down
    scan = await services.bills.scan(user.id, code())
    assert scan.status is (ScanStatus.UNAVAILABLE if down else ScanStatus.NOT_FOUND)
    assert not scan.transaction
    assert not await retry(session_factory)

    ekasa.down = False
    ekasa.receipts[RECEIPT_ID] = payload()
    assert await services.bills.list_finished_lookups() == []
    await make_due(session_factory)
    assert await retry(session_factory)

    assert await balance(services, wallet) == Decimal("99.39")
    async with session_factory() as session:
        bills = Services.from_session(session).bills
        [lookup] = await bills.list_finished_lookups()
        assert lookup.transaction
        assert lookup.transaction.bill
        await bills.forget_lookup(lookup)
        assert await bills.list_finished_lookups() == []
    assert not await retry(session_factory)


async def test_scanning_again_does_not_wait_for_the_worker(
    services: Services, session_factory: Sessions, user: User, wallet: Wallet, ekasa: FakeEkasa
) -> None:
    await services.bills.scan(user.id, code())
    ekasa.receipts[RECEIPT_ID] = payload()

    assert (await services.bills.scan(user.id, code())).status is ScanStatus.SAVED
    await make_due(session_factory)
    assert not await retry(session_factory)


async def test_worker_gives_up_after_four_days(
    services: Services, session_factory: Sessions, user: User, wallet: Wallet, ekasa: FakeEkasa
) -> None:
    await services.bills.scan(user.id, code())
    assert sum(RETRY_DELAYS, datetime.timedelta()) > datetime.timedelta(hours=96)

    for _ in RETRY_DELAYS:
        await make_due(session_factory)
        assert await retry(session_factory)

    async with session_factory() as session:
        [lookup] = await Services.from_session(session).bills.list_finished_lookups()
        assert not lookup.transaction
    # A new scan starts over.
    async with session_factory() as session:
        fresh = Services.from_session(session)
        assert (await fresh.bills.scan(user.id, code())).status is ScanStatus.NOT_FOUND
        assert await fresh.bills.list_finished_lookups() == []


async def test_total_entered_by_hand_is_kept(
    services: Services, session_factory: Sessions, user: User, wallet: Wallet, ekasa: FakeEkasa
) -> None:
    scan = await services.bills.scan(user.id, code())
    assert scan.lookup
    entered = await services.bills.enter_total(user.id, scan.lookup.id, Decimal(1))
    assert (entered.total, entered.date, entered.note) == (Decimal(1), today(), None)
    with pytest.raises(LookupNotFoundError):
        await services.bills.enter_total(user.id, scan.lookup.id, Decimal(1))

    ekasa.receipts[RECEIPT_ID] = payload()
    await make_due(session_factory)
    await retry(session_factory)

    assert await balance(services, wallet) == 99
    async with session_factory() as session:
        [saved] = await Services.from_session(session).transactions.list_latest(user.id, 10)
    assert (saved.total, saved.date, saved.note) == (
        Decimal(1),
        datetime.date(2026, 4, 2),
        "Lidl",
    )
    assert saved.bill
    assert len(saved.bill.items) == 2


async def test_offline_receipt_is_an_expense_at_once(
    services: Services, session_factory: Sessions, user: User, wallet: Wallet, ekasa: FakeEkasa
) -> None:
    scan = await services.bills.scan(user.id, code(OFFLINE))

    assert scan.status is ScanStatus.NOT_FOUND
    assert scan.transaction
    assert (scan.transaction.total, scan.transaction.date) == (
        Decimal("12.34"),
        datetime.date(2025, 12, 26),
    )
    # Deleting the expense also ends the lookup.
    await services.transactions.delete(user.id, scan.transaction.id)
    await make_due(session_factory)
    assert not await retry(session_factory)


async def test_cancelled_lookup(
    services: Services, session_factory: Sessions, user: User, wallet: Wallet
) -> None:
    scan = await services.bills.scan(user.id, code())
    assert scan.lookup
    stranger = await register(services, 2)
    with pytest.raises(LookupNotFoundError):
        await services.bills.cancel_lookup(stranger.id, scan.lookup.id)

    await services.bills.cancel_lookup(user.id, scan.lookup.id)

    await make_due(session_factory)
    assert not await retry(session_factory)


async def test_worker_survives_a_receipt_it_cannot_save(
    services: Services, session_factory: Sessions, user: User, wallet: Wallet, ekasa: FakeEkasa
) -> None:
    await services.bills.scan(user.id, code())
    await services.wallets.archive(user.id, wallet.id)
    ekasa.receipts[RECEIPT_ID] = payload()
    await make_due(session_factory)

    assert await retry(session_factory)
    assert not await retry(session_factory)


async def test_new_format_of_ekasa_does_not_lose_the_receipt(
    services: Services, user: User, wallet: Wallet, ekasa: FakeEkasa
) -> None:
    ekasa.receipts[RECEIPT_ID] = {"total": 5}

    assert (await services.bills.scan(user.id, code())).status is ScanStatus.UNAVAILABLE


async def test_user_and_worker_find_the_receipt_at_the_same_time(
    services: Services, session_factory: Sessions, user: User, wallet: Wallet, ekasa: FakeEkasa
) -> None:
    await services.bills.scan(user.id, code())
    await make_due(session_factory)
    ekasa.receipts[RECEIPT_ID] = payload()
    ekasa.meanwhile = lambda: retry(session_factory)
    async with session_factory() as session:
        scan = await Services.from_session(session).bills.scan(user.id, code())

        assert scan.status is ScanStatus.SAVED
        assert scan.transaction
        assert scan.transaction.bill
    assert await balance(services, wallet) == Decimal("99.39")
