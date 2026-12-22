import datetime
from decimal import Decimal

from hroshyky.domains.rates.nbu import NbuUnavailableError


class FakeNbu:
    """Knows the rates that a test gives it, by day."""

    def __init__(self) -> None:
        self.rates: dict[datetime.date, Decimal] = {}
        self.down = False
        self.questions: list[tuple[datetime.date, datetime.date]] = []

    async def find(self, first: datetime.date, last: datetime.date) -> dict[datetime.date, Decimal]:
        self.questions.append((first, last))
        if self.down:
            raise NbuUnavailableError
        return {day: rate for day, rate in self.rates.items() if first <= day <= last}
