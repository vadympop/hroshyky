from decimal import Decimal

from sqlalchemy import delete, func, select

from hroshyky.core.database.repository import UserOwnedRepository
from hroshyky.domains.imports.models import ImportedRow
from hroshyky.domains.transactions.models import Transaction, TransactionEntry


class ImportsRepository(UserOwnedRepository[ImportedRow]):
    model = ImportedRow

    async def keys(self, user_id: int) -> set[str]:
        return set(
            await self._session.scalars(
                select(ImportedRow.key).where(ImportedRow.user_id == user_id)
            )
        )

    async def totals(self, user_id: int) -> dict[int, Decimal]:
        """What the imported transactions have changed in each wallet, by wallet ID."""
        rows = await self._session.execute(
            select(TransactionEntry.wallet_id, func.sum(TransactionEntry.amount))
            .join(ImportedRow, ImportedRow.transaction_id == TransactionEntry.transaction_id)
            .where(ImportedRow.user_id == user_id, TransactionEntry.user_id == user_id)
            .group_by(TransactionEntry.wallet_id)
        )
        return {wallet_id: total for wallet_id, total in rows}

    async def delete_all(self, user_id: int) -> int:
        """Delete the imported transactions and forget the import. Return how many there were."""
        imported = select(ImportedRow.transaction_id).where(ImportedRow.user_id == user_id)
        deleted = await self._session.scalars(
            delete(Transaction)
            .where(Transaction.user_id == user_id, Transaction.id.in_(imported))
            .returning(Transaction.id)
        )
        count = len(deleted.all())
        await self._session.execute(delete(ImportedRow).where(ImportedRow.user_id == user_id))
        return count
