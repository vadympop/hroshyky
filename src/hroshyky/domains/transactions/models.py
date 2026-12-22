import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from hroshyky.core.database.base_model import Base, BigInt, BigIntPk, Money
from hroshyky.domains.categories.models import Category
from hroshyky.domains.transactions.enums import TransactionType
from hroshyky.domains.wallets.enums import Currency
from hroshyky.domains.wallets.models import Wallet

NOTE_MAX_LENGTH = 255


class Transaction(Base):
    """One movement of money. Its entries say which wallets it changed and by how much."""

    __tablename__ = "transactions"
    __table_args__ = (Index("ix_transactions_user_id_date", "user_id", "date"),)

    id: Mapped[BigIntPk]
    user_id: Mapped[BigInt] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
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

    @property
    def total(self) -> Decimal:
        """What an expense or an income adds up to, without the sign."""
        return abs(sum((entry.amount for entry in self.entries), Decimal(0)))

    @property
    def currency(self) -> Currency:
        return self.entries[0].wallet.currency


class TransactionEntry(Base):
    """The change of one wallet, in the currency of that wallet: negative when money leaves it."""

    __tablename__ = "transaction_entries"
    __table_args__ = (
        CheckConstraint("amount <> 0", name="amount_not_zero"),
        # For balances.
        Index("ix_transaction_entries_user_id_wallet_id", "user_id", "wallet_id"),
    )

    id: Mapped[BigIntPk]
    user_id: Mapped[BigInt] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    transaction_id: Mapped[BigInt] = mapped_column(
        ForeignKey("transactions.id", ondelete="CASCADE"), index=True
    )
    wallet_id: Mapped[BigInt] = mapped_column(ForeignKey("wallets.id"))
    amount: Mapped[Money]

    wallet: Mapped[Wallet] = relationship(lazy="selectin")
