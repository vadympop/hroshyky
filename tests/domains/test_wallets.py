import asyncio
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hroshyky.domains.services import Services
from hroshyky.domains.users.enums import Language
from hroshyky.domains.users.models import User
from hroshyky.domains.wallets.enums import Currency, WalletType
from hroshyky.domains.wallets.exceptions import (
    InvalidWalletNameError,
    WalletNameTakenError,
    WalletNotFoundError,
)
from hroshyky.domains.wallets.models import Wallet


async def create(services: Services, user_id: int, name: str = "Tatra") -> Wallet:
    return await services.wallets.create(
        user_id,
        name=name,
        type=WalletType.CARD,
        currency=Currency.EUR,
        opening_balance=Decimal("1250.10"),
    )


async def test_created_wallet_is_saved_exactly(
    session_factory: async_sessionmaker[AsyncSession], services: Services, user: User
) -> None:
    await create(services, user.id, "  Tatra   card ")

    async with session_factory() as session:
        [wallet] = await Services.from_session(session).wallets.list_active(user.id)
    assert (wallet.name, wallet.type, wallet.currency, wallet.opening_balance) == (
        "Tatra card",
        WalletType.CARD,
        Currency.EUR,
        Decimal("1250.10"),
    )


@pytest.mark.parametrize("name", ["", "   ", "x" * 33])
async def test_bad_names_are_rejected(services: Services, user: User, name: str) -> None:
    with pytest.raises(InvalidWalletNameError):
        await create(services, user.id, name)


async def test_a_name_is_unique_within_one_account(services: Services, user: User) -> None:
    other = await services.users.register_telegram(2, Language.EN)
    await create(services, user.id)
    await create(services, other.id)

    with pytest.raises(WalletNameTakenError):
        await create(services, user.id, "tatra")


async def test_double_tap_creates_one_wallet(
    session_factory: async_sessionmaker[AsyncSession], services: Services, user: User
) -> None:
    async def attempt() -> None:
        async with session_factory() as session:
            await create(Services.from_session(session), user.id)

    results = await asyncio.gather(*(attempt() for _ in range(5)), return_exceptions=True)

    assert results.count(None) == 1
    assert sum(isinstance(r, WalletNameTakenError) for r in results) == 4
    assert len(await services.wallets.list_active(user.id)) == 1


async def test_users_cannot_reach_each_others_wallets(services: Services, user: User) -> None:
    other = await services.users.register_telegram(2, Language.EN)
    wallet = await create(services, user.id)

    assert await services.wallets.list_active(other.id) == []
    for action in (services.wallets.get, services.wallets.archive, services.wallets.restore):
        with pytest.raises(WalletNotFoundError):
            await action(other.id, wallet.id)


async def test_archive_and_restore(services: Services, user: User) -> None:
    wallet = await create(services, user.id)

    await services.wallets.archive(user.id, wallet.id)
    assert await services.wallets.list_active(user.id) == []
    assert await services.wallets.list_archived(user.id) == [wallet]

    await services.wallets.restore(user.id, wallet.id)
    assert await services.wallets.list_active(user.id) == [wallet]
    assert await services.wallets.list_archived(user.id) == []


async def test_restore_is_refused_when_the_name_is_in_use(services: Services, user: User) -> None:
    old = await create(services, user.id)
    await services.wallets.archive(user.id, old.id)
    await create(services, user.id)

    with pytest.raises(WalletNameTakenError):
        await services.wallets.restore(user.id, old.id)
