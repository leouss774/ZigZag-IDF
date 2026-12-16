from datetime import UTC, datetime
from enum import Enum
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, field_validator


class SwipeAction(str, Enum):
    """What the user did with a card; ``pass`` carries no preference signal."""

    POSITIVE = "positive"
    NEGATIVE = "negative"
    PASS = "pass"


class SwipeDirection(str, Enum):
    """Explicit preference signal, the only kind that may update a profile."""

    POSITIVE = "positive"
    NEGATIVE = "negative"

    @property
    def sign(self) -> int:
        return 1 if self is SwipeDirection.POSITIVE else -1


class SwipeEvent(BaseModel):
    # Client-generated so a retried request is recognised and applied only once.
    event_id: UUID = Field(default_factory=uuid4)
    profile_id: UUID
    poi_id: str = Field(min_length=1)
    action: SwipeAction
    poi_tags: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("created_at")
    @classmethod
    def normalize_timestamp_to_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Swipe timestamps must include a timezone")
        return value.astimezone(UTC)

    @property
    def direction(self) -> SwipeDirection | None:
        """The explicit signal, or ``None`` for a pass."""
        if self.action is SwipeAction.PASS:
            return None
        return SwipeDirection(self.action.value)
