from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from shared.constants import Trait
from shared.schemas.poi import POI


class Card(BaseModel):
    card_id: UUID = Field(default_factory=uuid4)
    poi: POI
    explanation: str = ""
    # None when none of the POI's mapped traits is known for this profile.
    affinity_score: float | None = Field(default=None, ge=0.0, le=1.0)
    matched_traits: list[Trait] = Field(default_factory=list)
