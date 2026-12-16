"""add_auth_and_science_social_studies

Revision ID: a1b2c3d4e5f6
Revises: 48dd7e5d6709
Create Date: 2026-12-01 15:56:30.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str], None] = "48dd7e5d6709"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Extend subject_enum and add User auth/profile columns."""
    op.execute("ALTER TYPE subject_enum ADD VALUE IF NOT EXISTS 'SCIENCE'")
    op.execute("ALTER TYPE subject_enum ADD VALUE IF NOT EXISTS 'SOCIAL_STUDIES'")

    op.add_column(
        "users",
        sa.Column("password_hash", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column(
            "avatar_icon",
            sa.String(length=64),
            server_default="compass",
            nullable=False,
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    """Remove User auth/profile columns."""
    op.drop_column("users", "updated_at")
    op.drop_column("users", "avatar_icon")
    op.drop_column("users", "password_hash")
