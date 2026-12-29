from datetime import date as Date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Diet = Literal[
    "halal",
    "kosher",
    "vegan",
    "vegetarian",
    "gluten_free",
    "lactose_free",
    "no_pork",
    "no_alcohol",
]
Department = Literal["75", "77", "78", "91", "92", "93", "94", "95"]


class HardConstraints(BaseModel):
    """Rules that are never traded against preferences."""

    dietary: list[Diet] = Field(default_factory=list)
    pmr: bool = False


class TripConfig(BaseModel):
    """One day of a trip. Unknown keys are kept for the agents that define them."""

    model_config = ConfigDict(extra="allow")

    date: Date | None = None
    # Accommodation, start and end of the day. Bounds: Ile-de-France.
    start_latitude: float = Field(48.8566, ge=48.0, le=49.3)
    start_longitude: float = Field(2.3522, ge=1.4, le=3.6)
    day_start_min: int = Field(9 * 60, ge=0, le=24 * 60)
    day_end_min: int = Field(21 * 60, ge=0, le=24 * 60)
    budget_eur: float | None = Field(None, ge=0)
    max_walk_minutes: int | None = Field(None, ge=0)
    search_radius_m: float | None = Field(None, gt=0, le=60_000)
    departments: list[Department] | None = None
    hard_constraints: HardConstraints = Field(default_factory=HardConstraints)
    language: str = "fr"

    @model_validator(mode="after")
    def _day_has_a_length(self) -> "TripConfig":
        if self.day_end_min <= self.day_start_min:
            raise ValueError("day_end_min must be after day_start_min")
        return self
