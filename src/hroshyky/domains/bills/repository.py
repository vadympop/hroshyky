import datetime

from sqlalchemy import select

from hroshyky.core.database.repository import UserOwnedRepository
from hroshyky.domains.bills.models import Bill, ReceiptLookup


class BillsRepository(UserOwnedRepository[Bill]):
    model = Bill

    async def get_by_code(self, user_id: int, receipt_code: str) -> Bill | None:
        found = await self.get_many(user_id, Bill.receipt_code == receipt_code)
        return found[0] if found else None


class ReceiptLookupsRepository(UserOwnedRepository[ReceiptLookup]):
    model = ReceiptLookup

    async def get_by_code(self, user_id: int, receipt_code: str) -> ReceiptLookup | None:
        found = await self.get_many(user_id, ReceiptLookup.receipt_code == receipt_code)
        return found[0] if found else None

    async def lock(self, user_id: int, lookup_id: int) -> ReceiptLookup | None:
        """Read it again and let nobody else change it until the end of the transaction.

        The bot and the worker can work on the same lookup.
        """
        lookup: ReceiptLookup | None = await self._session.scalar(
            select(ReceiptLookup)
            .where(ReceiptLookup.user_id == user_id, ReceiptLookup.id == lookup_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return lookup

    # These two serve background jobs, which work for all users.

    async def next_due(self, now: datetime.datetime) -> ReceiptLookup | None:
        """The lookup that has waited the longest for its next attempt."""
        lookup: ReceiptLookup | None = await self._session.scalar(
            select(ReceiptLookup)
            .where(ReceiptLookup.next_attempt_at <= now)
            .order_by(ReceiptLookup.next_attempt_at)
            .limit(1)
        )
        return lookup

    async def list_finished(self) -> list[ReceiptLookup]:
        return await self._all(
            select(ReceiptLookup)
            .where(ReceiptLookup.next_attempt_at.is_(None))
            .order_by(ReceiptLookup.id)
        )
