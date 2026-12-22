from decimal import Decimal

from sqlalchemy import func, select

from hroshyky.core.database.repository import UserOwnedRepository
from hroshyky.domains.transactions.models import TransactionEntry
from hroshyky.domains.wallets.models import Wallet


class WalletsRepository(UserOwnedRepository[Wallet]):
    model = Wallet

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
