import datetime
from collections.abc import Mapping
from decimal import Decimal

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert

from hroshyky.core.database.repository import BaseRepository
from hroshyky.domains.rates.models import ExchangeRate
from hroshyky.domains.transactions.models import Transaction, TransactionEntry
from hroshyky.domains.wallets.enums import Currency
from hroshyky.domains.wallets.models import Wallet


class RatesRepository(BaseRepository[ExchangeRate]):
    """Serves a background job, which works for all users."""

    async def save(self, currency: Currency, rates: Mapping[datetime.date, Decimal]) -> None:
        """Days that already have a rate keep it."""
        if rates:
            await self._session.execute(
                insert(ExchangeRate).on_conflict_do_nothing(),
                [{"currency": currency, "date": day, "rate": rate} for day, rate in rates.items()],
            )

    async def days_without_rate(
        self, currency: Currency
    ) -> tuple[datetime.date, datetime.date] | None:
        """The first and the last day with an entry that has no rate yet."""
        rows = await self._session.execute(
            select(func.min(Transaction.date), func.max(Transaction.date))
            .join(TransactionEntry, TransactionEntry.transaction_id == Transaction.id)
            .join(Wallet, Wallet.id == TransactionEntry.wallet_id)
            .where(TransactionEntry.eur_rate.is_(None), Wallet.currency == currency)
        )
        first, last = rows.one()
        return (first, last) if first else None

    async def fill(self, currency: Currency, max_age: datetime.timedelta) -> None:
        """Give each entry without a rate the one of its day, or an earlier one of `max_age`."""
        rate = (
            select(ExchangeRate.rate)
            .where(
                ExchangeRate.currency == currency,
                ExchangeRate.date <= Transaction.date,
                ExchangeRate.date >= Transaction.date - max_age.days,
            )
            .order_by(ExchangeRate.date.desc())
            .limit(1)
            .correlate(Transaction)
            .scalar_subquery()
        )
        await self._session.execute(
            update(TransactionEntry)
            .where(
                TransactionEntry.eur_rate.is_(None),
                Transaction.id == TransactionEntry.transaction_id,
                Wallet.id == TransactionEntry.wallet_id,
                Wallet.currency == currency,
            )
            .values(eur_rate=rate)
            .execution_options(synchronize_session=False)
        )
