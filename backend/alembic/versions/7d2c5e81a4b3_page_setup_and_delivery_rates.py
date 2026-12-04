"""page setup flags and per-page delivery rates

Revision ID: 7d2c5e81a4b3
Revises: 89f180d0ae15
Create Date: 2026-12-04 21:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7d2c5e81a4b3"
down_revision: str | Sequence[str] | None = "89f180d0ae15"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# the rates every page used while they were hardcoded: (zone, charge, min_days, max_days)
OLD_RATES = [
    ("inside_dhaka", 60, 1, 2),
    ("sub_dhaka", 100, 2, 3),
    ("outside_dhaka", 120, 3, 5),
]


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "pages",
        sa.Column(
            "assistant_enabled", sa.Boolean(), server_default=sa.false(), nullable=False
        ),
    )
    op.add_column(
        "pages", sa.Column("free_delivery_min_total", sa.Numeric(12, 2), nullable=True)
    )
    op.add_column(
        "pages", sa.Column("tested_at", sa.DateTime(timezone=True), nullable=True)
    )

    op.create_table(
        "delivery_rates",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("page_id", sa.Uuid(), nullable=False),
        sa.Column(
            "zone",
            sa.Enum(
                "inside_dhaka",
                "sub_dhaka",
                "outside_dhaka",
                name="deliveryzone",
                native_enum=False,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column("charge", sa.Numeric(12, 2), nullable=False),
        sa.Column("min_days", sa.Integer(), nullable=False),
        sa.Column("max_days", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=True,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=True,
        ),
        sa.CheckConstraint("charge >= 0", name="ck_delivery_rates_charge"),
        sa.CheckConstraint(
            "0 <= min_days AND min_days <= max_days", name="ck_delivery_rates_days"
        ),
        sa.ForeignKeyConstraint(["page_id"], ["pages.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("page_id", "zone", name="uq_delivery_rates_page_zone"),
    )
    op.create_index(
        op.f("ix_delivery_rates_page_id"), "delivery_rates", ["page_id"], unique=False
    )

    # pages that already exist were replying before the switch existed: keep them live,
    # with the charges they were already using
    op.execute("UPDATE pages SET assistant_enabled = true")
    for zone, charge, min_days, max_days in OLD_RATES:
        op.execute(
            "INSERT INTO delivery_rates (id, page_id, zone, charge, min_days, max_days) "
            f"SELECT gen_random_uuid(), id, '{zone}', {charge}, {min_days}, {max_days} FROM pages"
        )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_delivery_rates_page_id"), table_name="delivery_rates")
    op.drop_table("delivery_rates")
    op.drop_column("pages", "tested_at")
    op.drop_column("pages", "free_delivery_min_total")
    op.drop_column("pages", "assistant_enabled")
