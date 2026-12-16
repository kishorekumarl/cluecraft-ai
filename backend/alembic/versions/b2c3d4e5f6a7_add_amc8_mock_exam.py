"""add_amc8_mock_exam

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-12-14 12:48:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "b2c3d4e5f6a7"
down_revision: Union[str, Sequence[str], None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Extend session_mode_enum and add AMC8_MOCK columns to test_sessions & question_attempts."""
    op.execute(
        "DO $$ BEGIN "
        "IF EXISTS (SELECT 1 FROM pg_type WHERE typname = 'session_mode_enum') THEN "
        "ALTER TYPE session_mode_enum ADD VALUE IF NOT EXISTS 'AMC8_MOCK'; "
        "END IF; "
        "END $$;"
    )

    op.add_column(
        "test_sessions",
        sa.Column("time_limit_seconds", sa.Integer(), nullable=True),
    )
    op.add_column(
        "test_sessions",
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "test_sessions",
        sa.Column(
            "question_order",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
    )
    op.add_column(
        "question_attempts",
        sa.Column(
            "is_flagged",
            sa.Boolean(),
            server_default="false",
            nullable=False,
        ),
    )


def downgrade() -> None:
    """Remove AMC8_MOCK columns."""
    op.drop_column("question_attempts", "is_flagged")
    op.drop_column("test_sessions", "question_order")
    op.drop_column("test_sessions", "expires_at")
    op.drop_column("test_sessions", "time_limit_seconds")
