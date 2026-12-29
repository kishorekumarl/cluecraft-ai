"""Add MISSED_REVIEW mode and topic_filter column to test_sessions.

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-12-27 09:45:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "c3d4e5f6a7b8"
down_revision = "b2c3d4e5f6a7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TYPE session_mode_enum ADD VALUE IF NOT EXISTS 'MISSED_REVIEW';"
    )
    op.add_column(
        "test_sessions",
        sa.Column("topic_filter", sa.String(length=120), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("test_sessions", "topic_filter")
