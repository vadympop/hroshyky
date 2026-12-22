import datetime

from sqlalchemy import ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from hroshyky.core.database.base_model import BigInt, Money, UserOwned
from hroshyky.domains.wallets.consts import NAME_MAX_LENGTH
from hroshyky.domains.wallets.enums import Currency, WalletType


class Wallet(UserOwned):
    __tablename__ = "wallets"
    __table_args__ = (
        # An archived wallet gives its name back.
        Index(
            "uq_wallets_user_id_name_active",
            "user_id",
            "name",
            unique=True,
            postgresql_where=text("archived_at IS NULL"),
        ),
    )

    user_id: Mapped[BigInt] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(NAME_MAX_LENGTH))
    type: Mapped[WalletType]
    currency: Mapped[Currency]
    opening_balance: Mapped[Money]
    archived_at: Mapped[datetime.datetime | None]

    @property
    def is_archived(self) -> bool:
        return self.archived_at is not None
