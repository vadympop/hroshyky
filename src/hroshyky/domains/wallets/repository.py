from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from hroshyky.domains.transactions.models import TransactionEntry
from hroshyky.domains.wallets.models import Wallet


class WalletsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, user_id: int, wallet_id: int) -> Wallet | None:
        wallet: Wallet | None = await self._session.scalar(
            select(Wallet).where(Wallet.user_id == user_id, Wallet.id == wallet_id)
        )
        return wallet

    async def list_for_user(self, user_id: int) -> list[Wallet]:
        result = await self._session.scalars(
            select(Wallet).where(Wallet.user_id == user_id).order_by(Wallet.id)
        )
        return list(result)

    async def balances(self, user_id: int) -> dict[int, Decimal]:
        """What is in each wallet now: the opening balance and every entry since."""
        entries = (
            select(TransactionEntry.wallet_id, func.sum(TransactionEntry.amount).label("total"))
            .where(TransactionEntry.user_id == user_id)
            .group_by(TransactionEntry.wallet_id)
            .subquery()
        )
        rows = await self._session.execute(
            select(Wallet.id, Wallet.opening_balance + func.coalesce(entries.c.total, 0))
            .outerjoin(entries, entries.c.wallet_id == Wallet.id)
            .where(Wallet.user_id == user_id)
        )
        return {wallet_id: balance for wallet_id, balance in rows}

    async def add(self, wallet: Wallet) -> None:
        self._session.add(wallet)
        await self._session.flush()
