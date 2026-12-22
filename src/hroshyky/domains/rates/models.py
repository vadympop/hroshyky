import datetime

from sqlalchemy import CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column

from hroshyky.core.database.base_model import Base, Rate
from hroshyky.domains.wallets.enums import Currency


class ExchangeRate(Base):
    """The official rate of one day. It is the same for all users."""

    __tablename__ = "exchange_rates"
    __table_args__ = (CheckConstraint("rate > 0", name="rate_positive"),)

    currency: Mapped[Currency] = mapped_column(primary_key=True)
    date: Mapped[datetime.date] = mapped_column(primary_key=True)
    # How much of the currency one euro was.
    rate: Mapped[Rate]
