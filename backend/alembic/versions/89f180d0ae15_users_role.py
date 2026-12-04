"""users role

Revision ID: 89f180d0ae15
Revises: 31f4194ac201
Create Date: 2026-12-04 18:29:25.201533

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "89f180d0ae15"
down_revision: str | Sequence[str] | None = "31f4194ac201"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # existing users are all shop owners; platform admins are promoted by hand
    op.add_column(
        "users",
        sa.Column(
            "role",
            sa.Enum(
                "platform_admin",
                "shop_owner",
                name="userrole",
                native_enum=False,
                length=30,
            ),
            server_default="shop_owner",
            nullable=False,
        ),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("users", "role")
