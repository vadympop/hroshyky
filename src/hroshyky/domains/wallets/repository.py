from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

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

    async def add(self, wallet: Wallet) -> None:
        self._session.add(wallet)
        await self._session.flush()

    async def flush(self) -> None:
        await self._session.flush()
