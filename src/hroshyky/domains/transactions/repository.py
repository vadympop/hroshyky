from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from hroshyky.domains.categories.models import Category
from hroshyky.domains.transactions.enums import TransactionType
from hroshyky.domains.transactions.models import Transaction, TransactionEntry
from hroshyky.domains.wallets.enums import Currency
from hroshyky.domains.wallets.models import Wallet


class TransactionsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, user_id: int, transaction_id: int) -> Transaction | None:
        transaction: Transaction | None = await self._session.scalar(
            select(Transaction).where(
                Transaction.user_id == user_id, Transaction.id == transaction_id
            )
        )
        return transaction

    async def list_latest(self, user_id: int, limit: int, offset: int) -> list[Transaction]:
        """Newest day first; within a day, the last one entered first."""
        result = await self._session.scalars(
            select(Transaction)
            .where(Transaction.user_id == user_id)
            .order_by(Transaction.date.desc(), Transaction.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result)

    async def add(self, transaction: Transaction) -> None:
        self._session.add(transaction)
        await self._session.flush()

    async def delete(self, transaction: Transaction) -> None:
        await self._session.delete(transaction)
        await self._session.flush()

    async def last_wallet(self, user_id: int, currency: Currency | None) -> Wallet | None:
        """The active wallet of the latest expense or income, optionally in one currency."""
        query = (
            select(Wallet)
            .join(TransactionEntry, TransactionEntry.wallet_id == Wallet.id)
            .join(Transaction, Transaction.id == TransactionEntry.transaction_id)
            .where(
                Transaction.user_id == user_id,
                Transaction.type.in_([TransactionType.EXPENSE, TransactionType.INCOME]),
                Wallet.archived_at.is_(None),
            )
            .order_by(Transaction.id.desc(), TransactionEntry.id)
            .limit(1)
        )
        if currency is not None:
            query = query.where(Wallet.currency == currency)
        wallet: Wallet | None = await self._session.scalar(query)
        return wallet

    async def last_category(self, user_id: int, note: str) -> Category | None:
        """The category of the latest expense with the same note, in any letter case."""
        category: Category | None = await self._session.scalar(
            select(Category)
            .join(Transaction, Transaction.category_id == Category.id)
            .where(
                Transaction.user_id == user_id,
                Transaction.type == TransactionType.EXPENSE,
                func.lower(Transaction.note) == func.lower(note),
            )
            .order_by(Transaction.id.desc())
            .limit(1)
        )
        return category
