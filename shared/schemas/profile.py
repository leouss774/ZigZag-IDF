from datetime import UTC, datetime
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, StrictInt, field_validator, model_validator

from shared.constants import Archetype, Trait


def _utc_now() -> datetime:
    return datetime.now(UTC)


class TraitEstimate(BaseModel):
    score: float = Field(ge=0.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)


class Profile(BaseModel):
    profile_id: UUID = Field(default_factory=uuid4)
    traits: dict[Trait, TraitEstimate] = Field(default_factory=dict)
    primary_archetype: Archetype | None = None
    secondary_archetype: Archetype | None = None
    created_at: datetime = Field(default_factory=_utc_now)
    updated_at: datetime = Field(default_factory=_utc_now)

    @property
    def completion(self) -> float:
        """Mean confidence over the full trait vocabulary; unknown traits count as 0."""
        total = sum(estimate.confidence for estimate in self.traits.values())
        return total / len(Trait)

    @field_validator("created_at", "updated_at")
    @classmethod
    def normalize_timestamp_to_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Profile timestamps must include a timezone")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def validate_profile_timestamps_and_archetypes(self) -> "Profile":
        if self.updated_at < self.created_at:
            raise ValueError("updated_at cannot be earlier than created_at")
        if (
            self.primary_archetype is not None
            and self.primary_archetype == self.secondary_archetype
        ):
            raise ValueError("Primary and secondary archetypes must be different")
        return self


class QuestionnaireSubmission(BaseModel):
    """Answers keyed by question ID: 1-5, or ``None`` when skipped (never neutral)."""

    answers: dict[str, StrictInt | None]

    @field_validator("answers")
    @classmethod
    def validate_answer_scale(cls, answers: dict[str, int | None]) -> dict[str, int | None]:
        for question_id, answer in answers.items():
            if answer is not None and not 1 <= answer <= 5:
                raise ValueError(f"Answer for {question_id!r} must be an integer from 1 to 5")
        return answers
