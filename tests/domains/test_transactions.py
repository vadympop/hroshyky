from decimal import Decimal

import pytest

from hroshyky.domains.services import Services
from hroshyky.domains.transactions.enums import TransactionType
from hroshyky.domains.transactions.exceptions import (
    InvalidAmountError,
    InvalidNoteError,
    SameWalletError,
    TransactionNotFoundError,
)
from hroshyky.domains.transactions.service import today
from hroshyky.domains.users.models import User
from hroshyky.domains.wallets.enums import Currency, WalletType
from hroshyky.domains.wallets.exceptions import WalletArchivedError, WalletNotFoundError
from hroshyky.domains.wallets.models import Wallet
from tests.conftest import register


async def add_wallet(
    services: Services,
    user: User,
    name: str = "Tatra",
    balance: str = "100",
    currency: Currency = Currency.EUR,
) -> Wallet:
    return await services.wallets.create(
        user.id,
        name=name,
        type=WalletType.CARD,
        currency=currency,
        opening_balance=Decimal(balance),
    )


async def balance(services: Services, wallet: Wallet) -> Decimal:
    return (await services.wallets.balances(wallet.user_id))[wallet.id]


async def test_expense_and_income_change_the_balance(services: Services, user: User) -> None:
    wallet = await add_wallet(services, user)
    untouched = await add_wallet(services, user, "Mono", "5")

    expense = await services.transactions.add_expense(
        user.id, wallet.id, Decimal("12.50"), " big   lunch "
    )
    await services.transactions.add_income(user.id, wallet.id, Decimal("0.10"))

    assert (expense.type, expense.date, expense.note, expense.total, expense.currency) == (
        TransactionType.EXPENSE,
        today(),
        "big lunch",
        Decimal("12.50"),
        Currency.EUR,
    )
    assert await services.wallets.balances(user.id) == {
        wallet.id: Decimal("87.60"),
        untouched.id: Decimal("5.00"),
    }


async def test_transfer_moves_money(services: Services, user: User) -> None:
    card = await add_wallet(services, user)
    cash = await add_wallet(services, user, "Cash", "0")

    await services.transactions.transfer(user.id, card.id, cash.id, Decimal(40))

    assert await services.wallets.balances(user.id) == {card.id: 60, cash.id: 40}


async def test_transfer_between_currencies(services: Services, user: User) -> None:
    tatra = await add_wallet(services, user)
    mono = await add_wallet(services, user, "Mono", "0", Currency.UAH)

    await services.transactions.transfer(user.id, tatra.id, mono.id, Decimal(10), Decimal("488.5"))

    assert await services.wallets.balances(user.id) == {tatra.id: 90, mono.id: Decimal("488.50")}


async def test_transfer_needs_two_wallets(services: Services, user: User) -> None:
    wallet = await add_wallet(services, user)

    with pytest.raises(SameWalletError):
        await services.transactions.transfer(user.id, wallet.id, wallet.id, Decimal(1))


@pytest.mark.parametrize("counted", ["23.40", "250", "-5"])
async def test_adjusting_sets_the_balance(services: Services, user: User, counted: str) -> None:
    wallet = await add_wallet(services, user)
    await services.transactions.add_expense(user.id, wallet.id, Decimal(1))

    adjustment = await services.transactions.adjust_balance(user.id, wallet.id, Decimal(counted))

    assert adjustment is not None
    assert adjustment.type is TransactionType.ADJUSTMENT
    assert await balance(services, wallet) == Decimal(counted)
    assert await services.transactions.adjust_balance(user.id, wallet.id, Decimal(counted)) is None


async def test_deleting_gives_the_money_back(services: Services, user: User) -> None:
    wallet = await add_wallet(services, user)
    expense = await services.transactions.add_expense(user.id, wallet.id, Decimal(30))

    await services.transactions.delete(user.id, expense.id)

    assert await balance(services, wallet) == 100
    with pytest.raises(TransactionNotFoundError):
        await services.transactions.delete(user.id, expense.id)


@pytest.mark.parametrize("amount", ["0", "-5"])
async def test_amount_must_be_positive(services: Services, user: User, amount: str) -> None:
    wallet = await add_wallet(services, user)

    with pytest.raises(InvalidAmountError):
        await services.transactions.add_expense(user.id, wallet.id, Decimal(amount))


async def test_note_that_is_too_long(services: Services, user: User) -> None:
    wallet = await add_wallet(services, user)

    with pytest.raises(InvalidNoteError):
        await services.transactions.add_expense(user.id, wallet.id, Decimal(1), "x" * 256)


async def test_archived_wallet_takes_no_new_transactions(services: Services, user: User) -> None:
    wallet = await add_wallet(services, user)
    await services.wallets.archive(user.id, wallet.id)

    with pytest.raises(WalletArchivedError):
        await services.transactions.add_expense(user.id, wallet.id, Decimal(1))
    assert await services.transactions.default_wallet(user.id) is None


async def test_the_wallet_used_last_is_the_default(services: Services, user: User) -> None:
    tatra = await add_wallet(services, user)
    mono = await add_wallet(services, user, "Mono", currency=Currency.UAH)
    default = services.transactions.default_wallet
    assert await default(user.id) is tatra
    assert await default(user.id, Currency.UAH) is mono

    await services.transactions.add_expense(user.id, mono.id, Decimal(1))

    assert await default(user.id) is mono
    assert await default(user.id, Currency.EUR) is tatra


async def test_latest_come_newest_first(services: Services, user: User) -> None:
    wallet = await add_wallet(services, user)
    ids = [
        (await services.transactions.add_expense(user.id, wallet.id, Decimal(1))).id
        for _ in range(3)
    ]

    page = await services.transactions.list_latest(user.id, limit=2)
    rest = await services.transactions.list_latest(user.id, limit=2, offset=2)

    assert [t.id for t in page + rest] == ids[::-1]


async def test_users_cannot_reach_each_others_transactions(services: Services, user: User) -> None:
    other = await register(services, 2)
    wallet = await add_wallet(services, user)
    expense = await services.transactions.add_expense(user.id, wallet.id, Decimal(1), "lunch")

    for action in (services.transactions.get, services.transactions.delete):
        with pytest.raises(TransactionNotFoundError):
            await action(other.id, expense.id)
    with pytest.raises(WalletNotFoundError):
        await services.transactions.add_expense(other.id, wallet.id, Decimal(1))
    assert await services.transactions.list_latest(other.id, limit=5) == []
    assert await services.wallets.balances(other.id) == {}
