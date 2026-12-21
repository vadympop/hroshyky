import datetime

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from hroshyky.core.database.base_model import Base, BigInt, BigIntPk


class Invitation(Base):
    """A link that lets one person in. A cancelled one is deleted."""

    __tablename__ = "invitations"

    id: Mapped[BigIntPk]
    # Who created it. Empty for a link created on the server, which makes its user an owner.
    user_id: Mapped[BigInt | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    code: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime.datetime]
    # Stays set when the account that joined is deleted, so the link never works again.
    used_at: Mapped[datetime.datetime | None]
    used_by_id: Mapped[BigInt | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    # The name the person had when they joined, so that the owner can recognise them.
    used_by_name: Mapped[str | None] = mapped_column(String(255))

    @property
    def makes_owner(self) -> bool:
        return self.user_id is None
