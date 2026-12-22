"""Exchange rates, and the rate of each entry.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-22
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "exchange_rates",
        sa.Column(
            "currency",
            sa.String(length=32),
            nullable=False,
        ),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("rate", sa.Numeric(precision=16, scale=6), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("rate > 0", name=op.f("ck_exchange_rates_rate_positive")),
        sa.PrimaryKeyConstraint("currency", "date", name=op.f("pk_exchange_rates")),
    )
    op.add_column(
        "transaction_entries",
        sa.Column("eur_rate", sa.Numeric(precision=16, scale=6), nullable=True),
    )
    op.create_check_constraint(
        op.f("ck_transaction_entries_eur_rate_positive"), "transaction_entries", "eur_rate > 0"
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_transaction_entries_eur_rate_positive"), "transaction_entries")
    op.drop_column("transaction_entries", "eur_rate")
    op.drop_table("exchange_rates")
