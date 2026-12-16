"""Add user_profiles and swipe_events tables.

Revision ID: 0003_user_profiles
Revises: 0002_plans_table
Create Date: 2026-12-16
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_user_profiles"
down_revision: str | None = "0002_plans_table"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _jsonb() -> postgresql.JSONB:
    return postgresql.JSONB(astext_type=sa.Text())


def upgrade() -> None:
    op.create_table(
        "user_profiles",
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("profile", _jsonb(), nullable=False),
        sa.Column("questionnaire_baseline", _jsonb(), nullable=False),
        sa.Column("active_swipe_feedback", _jsonb(), nullable=False),
        sa.Column("passed_poi_ids", _jsonb(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("profile_id", name=op.f("pk_user_profiles")),
    )
    op.create_table(
        "swipe_events",
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("poi_id", sa.String(length=256), nullable=False),
        sa.Column("action", sa.String(length=16), nullable=False),
        sa.Column("poi_tags", _jsonb(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["user_profiles.profile_id"],
            name=op.f("fk_swipe_events_profile_id_user_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("event_id", name=op.f("pk_swipe_events")),
    )
    op.create_index("ix_swipe_events_profile_id", "swipe_events", ["profile_id"])


def downgrade() -> None:
    op.drop_index("ix_swipe_events_profile_id", table_name="swipe_events")
    op.drop_table("swipe_events")
    op.drop_table("user_profiles")
