"""Keep on plans what replanning needs: profile, scores, travel times, locks.

Revision ID: 0005_plan_replanning_state
Revises: 0004_poi_image_url
Create Date: 2026-12-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_plan_replanning_state"
down_revision: str | None = "0004_poi_image_url"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON_COLUMNS = ("scores_by_id", "travel_matrix_min", "locked_ids", "excluded_poi_ids")


def upgrade() -> None:
    op.add_column("plans", sa.Column("profile_id", sa.String(length=36), nullable=True))
    for name in JSON_COLUMNS:
        op.add_column("plans", sa.Column(name, postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    for name in (*JSON_COLUMNS, "profile_id"):
        op.drop_column("plans", name)
