from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from hroshyky.core.database.base_model import BigInt, UserOwned
from hroshyky.domains.transactions.models import Transaction


class ImportedRow(UserOwned):
    """Remembers what came from the spreadsheet, so that it is not imported twice.

    It outlives its transaction: what the user has deleted does not come back with the next import.
    """

    __tablename__ = "imported_rows"
    __table_args__ = (UniqueConstraint("user_id", "key"),)

    key: Mapped[str] = mapped_column(String(64))
    transaction_id: Mapped[BigInt | None] = mapped_column(
        ForeignKey("transactions.id", ondelete="SET NULL"), index=True
    )

    transaction: Mapped[Transaction | None] = relationship(lazy="raise")
