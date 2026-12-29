"""Keep the agents' message log with each plan.

Revision ID: 0006_plan_messages
Revises: 0005_plan_replanning_state
Create Date: 2026-12-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_plan_messages"
down_revision: str | None = "0005_plan_replanning_state"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("plans", sa.Column("messages", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("plans", "messages")
