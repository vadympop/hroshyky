import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from hroshyky.core.database.base_model import BigInt, Money, Rate, UserOwned
from hroshyky.domains.categories.models import Category
from hroshyky.domains.transactions.consts import NOTE_MAX_LENGTH
from hroshyky.domains.transactions.enums import TransactionType
from hroshyky.domains.wallets.enums import Currency
from hroshyky.domains.wallets.models import Wallet

if TYPE_CHECKING:
    from hroshyky.domains.bills.models import Bill


class Transaction(UserOwned):
    """One movement of money. Its entries say which wallets it changed and by how much."""

    __tablename__ = "transactions"
    __table_args__ = (Index("ix_transactions_user_id_date", "user_id", "date"),)

    type: Mapped[TransactionType]
    # The user's local day.
    date: Mapped[datetime.date]
    category_id: Mapped[BigInt | None] = mapped_column(ForeignKey("categories.id"), index=True)
    note: Mapped[str | None] = mapped_column(String(NOTE_MAX_LENGTH))

    category: Mapped[Category | None] = relationship(lazy="selectin")
    # The first entry is the main wallet of the transaction.
    entries: Mapped[list[TransactionEntry]] = relationship(
        lazy="selectin", order_by="TransactionEntry.id", cascade="all, delete-orphan"
    )
    # The receipt, if there is one.
    bill: Mapped[Bill | None] = relationship(
        "Bill",
        lazy="selectin",
        back_populates="transaction",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __init__(self, **values: Any) -> None:
        # Otherwise reading `bill` of a transaction that was just saved would need a query.
        super().__init__(**{"bill": None, **values})

    @property
    def total(self) -> Decimal:
        """What an expense or an income adds up to, without the sign."""
        return abs(sum((entry.amount for entry in self.entries), Decimal(0)))

    @property
    def currency(self) -> Currency:
        return self.entries[0].wallet.currency


class TransactionEntry(UserOwned):
    """The change of one wallet, in the currency of that wallet: negative when money leaves it."""

    __tablename__ = "transaction_entries"
    __table_args__ = (
        CheckConstraint("amount <> 0", name="amount_not_zero"),
        CheckConstraint("eur_rate > 0", name="eur_rate_positive"),
        # For balances.
        Index("ix_transaction_entries_user_id_wallet_id", "user_id", "wallet_id"),
    )

    transaction_id: Mapped[BigInt] = mapped_column(
        ForeignKey("transactions.id", ondelete="CASCADE"), index=True
    )
    wallet_id: Mapped[BigInt] = mapped_column(ForeignKey("wallets.id"))
    amount: Mapped[Money]
    # How much of the wallet's currency one euro was that day. It is copied here, so the value of
    # an old entry never changes. Empty for euros, and until the worker has filled it in.
    eur_rate: Mapped[Rate | None]

    wallet: Mapped[Wallet] = relationship(lazy="selectin")

    @property
    def euros(self) -> Decimal | None:
        """The amount in euros, not rounded, or `None` while the rate is not known."""
        if self.wallet.currency is Currency.EUR:
            return self.amount
        return self.amount / self.eur_rate if self.eur_rate else None
