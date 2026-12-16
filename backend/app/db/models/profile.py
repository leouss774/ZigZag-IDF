import uuid
from datetime import datetime
from typing import Any, ClassVar

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.db.base import Base

# JSONB on PostgreSQL, plain JSON elsewhere (SQLite in tests).
_JSON = JSON().with_variant(JSONB(), "postgresql")


class UserProfileRecord(Base):
    """A user's profile plus the evidence needed to recompute it."""

    __tablename__ = "user_profiles"

    profile_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    profile: Mapped[dict[str, Any]] = mapped_column(_JSON, nullable=False)
    questionnaire_baseline: Mapped[dict[str, Any]] = mapped_column(_JSON, nullable=False)
    active_swipe_feedback: Mapped[dict[str, Any]] = mapped_column(_JSON, nullable=False)
    passed_poi_ids: Mapped[list[str]] = mapped_column(_JSON, nullable=False)
    # Optimistic locking: an UPDATE only succeeds if nobody saved in between.
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __mapper_args__: ClassVar[dict[str, Any]] = {"version_id_col": version}


class SwipeEventRecord(Base):
    """Swipe history, kept apart from the profile; the primary key makes retries no-ops."""

    __tablename__ = "swipe_events"

    event_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("user_profiles.profile_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    poi_id: Mapped[str] = mapped_column(String(256), nullable=False)
    action: Mapped[str] = mapped_column(String(16), nullable=False)
    poi_tags: Mapped[list[str]] = mapped_column(_JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
