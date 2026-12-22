from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.exc import IntegrityError

from hroshyky.core.database.uow import UoW
from hroshyky.domains.wallets.consts import NAME_MAX_LENGTH
from hroshyky.domains.wallets.enums import Currency, WalletType
from hroshyky.domains.wallets.exceptions import (
    InvalidWalletNameError,
    WalletNameTakenError,
    WalletNotFoundError,
)
from hroshyky.domains.wallets.models import Wallet
from hroshyky.domains.wallets.repository import WalletsRepository


class WalletsService:
    def __init__(self, wallets: WalletsRepository, uow: UoW) -> None:
        self._wallets = wallets
        self._uow = uow

    async def get(self, user_id: int, wallet_id: int) -> Wallet:
        wallet = await self._wallets.get(user_id, wallet_id)
        if wallet is None:
            raise WalletNotFoundError
        return wallet

    async def list_active(self, user_id: int) -> list[Wallet]:
        return [w for w in await self._wallets.get_many(user_id) if not w.is_archived]

    async def list_archived(self, user_id: int) -> list[Wallet]:
        return [w for w in await self._wallets.get_many(user_id) if w.is_archived]

    async def balances(self, user_id: int) -> dict[int, Decimal]:
        """What is in each of the user's wallets now, by wallet ID."""
        return await self._wallets.balances(user_id)

    async def check_name(self, user_id: int, name: str) -> str:
        """Return the cleaned name, or raise if the user cannot give it to a wallet."""
        name = " ".join(name.split())
        if not 1 <= len(name) <= NAME_MAX_LENGTH:
            raise InvalidWalletNameError
        active = await self.list_active(user_id)
        if any(wallet.name.casefold() == name.casefold() for wallet in active):
            raise WalletNameTakenError
        return name

    async def create(
        self,
        user_id: int,
        *,
        name: str,
        type: WalletType,
        currency: Currency,
        opening_balance: Decimal,
    ) -> Wallet:
        wallet = Wallet(
            user_id=user_id,
            name=await self.check_name(user_id, name),
            type=type,
            currency=currency,
            opening_balance=opening_balance,
        )
        async with self._unique_name():
            await self._wallets.add(wallet)
        return wallet

    async def archive(self, user_id: int, wallet_id: int) -> Wallet:
        """Hide a wallet from the list. Its history stays, and it can be restored."""
        wallet = await self.get(user_id, wallet_id)
        if not wallet.is_archived:
            async with self._uow:
                wallet.archived_at = datetime.now(UTC)
        return wallet

    async def restore(self, user_id: int, wallet_id: int) -> Wallet:
        wallet = await self.get(user_id, wallet_id)
        if wallet.is_archived:
            await self.check_name(user_id, wallet.name)
            async with self._unique_name():
                wallet.archived_at = None
                await self._uow.flush()
        return wallet

    @asynccontextmanager
    async def _unique_name(self) -> AsyncIterator[None]:
        """`check_name` can lose a race with a parallel request; the index cannot."""
        try:
            async with self._uow:
                yield
        except IntegrityError as error:
            raise WalletNameTakenError from error
