import datetime

from sqlalchemy import func, select

from hroshyky.core.database.repository import UserOwnedRepository
from hroshyky.domains.categories.models import Category
from hroshyky.domains.transactions.enums import TransactionType
from hroshyky.domains.transactions.models import Transaction, TransactionEntry
from hroshyky.domains.wallets.enums import Currency
from hroshyky.domains.wallets.models import Wallet


class TransactionsRepository(UserOwnedRepository[Transaction]):
    model = Transaction

    async def list_latest(self, user_id: int, limit: int, offset: int) -> list[Transaction]:
        """Newest day first; within a day, the last one entered first."""
        return await self.get_many(
            user_id,
            order_by=[Transaction.date.desc(), Transaction.id.desc()],
            limit=limit,
            offset=offset,
        )

    async def list_between(
        self, user_id: int, first: datetime.date, last: datetime.date
    ) -> list[Transaction]:
        return await self.get_many(user_id, Transaction.date.between(first, last))

    async def first_date(self, user_id: int) -> datetime.date | None:
        """The day of the oldest transaction."""
        day: datetime.date | None = await self._session.scalar(
            select(func.min(Transaction.date)).where(Transaction.user_id == user_id)
        )
        return day

    async def last_wallet(self, user_id: int, currency: Currency | None) -> Wallet | None:
        """The active wallet of the latest expense or income, optionally in one currency.

        The date comes before the ID, because an import adds old expenses with new IDs.
        """
        query = (
            select(Wallet)
            .join(TransactionEntry, TransactionEntry.wallet_id == Wallet.id)
            .join(Transaction, Transaction.id == TransactionEntry.transaction_id)
            .where(
                Transaction.user_id == user_id,
                Transaction.type.in_([TransactionType.EXPENSE, TransactionType.INCOME]),
                Wallet.archived_at.is_(None),
            )
            .order_by(Transaction.date.desc(), Transaction.id.desc(), TransactionEntry.id)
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
            .order_by(Transaction.date.desc(), Transaction.id.desc())
            .limit(1)
        )
        return category
