import datetime

from hroshyky.core.database.uow import UoW
from hroshyky.domains.rates.consts import MAX_RATE_AGE
from hroshyky.domains.rates.nbu import Nbu, NbuUnavailableError
from hroshyky.domains.rates.repository import RatesRepository
from hroshyky.domains.wallets.enums import Currency


class RatesService:
    def __init__(self, rates: RatesRepository, nbu: Nbu, uow: UoW) -> None:
        self._rates = rates
        self._nbu = nbu
        self._uow = uow

    async def fill_missing(self) -> bool:
        """Give every hryvnia entry the rate of its day. Return `False` if some have to wait.

        The bank is asked only for days that are not saved yet.
        """
        if await self._rates.days_without_rate(Currency.UAH) is None:
            return True
        async with self._uow:
            await self._rates.fill(Currency.UAH, max_age=datetime.timedelta(0))
        days = await self._rates.days_without_rate(Currency.UAH)
        if days is None:
            return True
        first, last = days
        try:
            found = await self._nbu.find(first - MAX_RATE_AGE, last)
        except NbuUnavailableError:
            return False
        async with self._uow:
            await self._rates.save(Currency.UAH, found)
            await self._rates.fill(Currency.UAH, max_age=MAX_RATE_AGE)
        return await self._rates.days_without_rate(Currency.UAH) is None
