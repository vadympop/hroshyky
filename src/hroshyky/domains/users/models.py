from sqlalchemy import ForeignKey, String, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column

from hroshyky.core.database.base_model import Base, BigInt, BigIntPk
from hroshyky.domains.users.enums import IdentityProvider, Language


class User(Base):
    __tablename__ = "users"

    id: Mapped[BigIntPk]
    language: Mapped[Language]
    # Only owners can invite people.
    is_owner: Mapped[bool] = mapped_column(default=False, server_default=false())


class UserIdentity(Base):
    """One way to log in to an account. An account can have several."""

    __tablename__ = "user_identities"
    __table_args__ = (UniqueConstraint("provider", "external_id"),)

    id: Mapped[BigIntPk]
    user_id: Mapped[BigInt] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    provider: Mapped[IdentityProvider]
    external_id: Mapped[str] = mapped_column(String(255))
