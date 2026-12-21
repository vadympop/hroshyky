from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from hroshyky.core.database.base_model import Base, BigInt, BigIntPk
from hroshyky.domains.categories.enums import DefaultCategory


class Category(Base):
    """A spending category that belongs to one user.

    A default category has a `code` and no `name`, so it follows the user's language.
    A name of the user's own replaces the translation.
    """

    __tablename__ = "categories"
    __table_args__ = (
        UniqueConstraint("user_id", "code"),
        CheckConstraint("code IS NOT NULL OR name IS NOT NULL", name="has_code_or_name"),
    )

    id: Mapped[BigIntPk]
    user_id: Mapped[BigInt] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    parent_id: Mapped[BigInt | None] = mapped_column(ForeignKey("categories.id"), index=True)
    code: Mapped[DefaultCategory | None]
    name: Mapped[str | None] = mapped_column(String(64))
