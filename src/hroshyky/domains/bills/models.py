import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from hroshyky.core.database.base_model import BigInt, Money, UserOwned
from hroshyky.domains.bills.consts import CODE_MAX_LENGTH, NAME_MAX_LENGTH
from hroshyky.domains.bills.enums import BillSource, ItemType, Unit
from hroshyky.domains.categories.models import Category
from hroshyky.domains.transactions.models import Transaction


class Bill(UserOwned):
    """The document behind a transaction, with everything that was bought.

    The transaction says how much money moved and when. The user can correct it, and the bill
    keeps what the receipt says.
    """

    __tablename__ = "bills"
    # Nobody can save the same receipt twice.
    __table_args__ = (UniqueConstraint("user_id", "receipt_code"),)

    transaction_id: Mapped[BigInt] = mapped_column(
        ForeignKey("transactions.id", ondelete="CASCADE"), unique=True
    )
    source: Mapped[BillSource]
    shop: Mapped[str | None] = mapped_column(String(NAME_MAX_LENGTH))
    total: Mapped[Money]
    # Empty when only the day is known, which the transaction has.
    issued_at: Mapped[datetime.datetime | None]
    # What the QR code says, see `ReceiptCode`.
    receipt_code: Mapped[str | None] = mapped_column(String(CODE_MAX_LENGTH))
    # The receipt as it arrived, so that it can be read again when the parser improves.
    payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True), deferred=True)

    # A transaction loads its bill, not the other way round.
    transaction: Mapped[Transaction] = relationship(lazy="raise_on_sql", back_populates="bill")
    items: Mapped[list[BillItem]] = relationship(
        lazy="selectin",
        order_by="BillItem.id",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class BillItem(UserOwned):
    """One line of a bill."""

    __tablename__ = "bill_items"

    bill_id: Mapped[BigInt] = mapped_column(ForeignKey("bills.id", ondelete="CASCADE"), index=True)
    type: Mapped[ItemType] = mapped_column(default=ItemType.SALE)
    name: Mapped[str] = mapped_column(String(NAME_MAX_LENGTH))
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 4))
    unit: Mapped[Unit]
    # What was paid for the whole line, after the discount. Negative when money came back.
    total: Mapped[Money]
    # How much the line was cheaper, zero or more.
    discount: Mapped[Money] = mapped_column(default=Decimal(0))
    vat_rate: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    # Empty means the category of the transaction.
    category_id: Mapped[BigInt | None] = mapped_column(ForeignKey("categories.id"), index=True)

    category: Mapped[Category | None] = relationship(lazy="selectin")


class ReceiptLookup(UserOwned):
    """A scanned receipt that eKasa did not return yet.

    The worker keeps asking for it. When it stops, because the receipt was found or the time ran
    out, the bot tells the user and removes the lookup.
    """

    __tablename__ = "receipt_lookups"
    __table_args__ = (UniqueConstraint("user_id", "receipt_code"),)

    receipt_code: Mapped[str] = mapped_column(String(CODE_MAX_LENGTH))
    attempts: Mapped[int] = mapped_column(default=0)
    # Empty when there is nothing more to try.
    next_attempt_at: Mapped[datetime.datetime | None]
    # The expense, if the user entered it by hand in the meantime. Deleting it ends the lookup.
    transaction_id: Mapped[BigInt | None] = mapped_column(
        ForeignKey("transactions.id", ondelete="CASCADE"), index=True
    )

    transaction: Mapped[Transaction | None] = relationship(lazy="selectin")
