from pydantic import BaseModel, Field


class Profile(BaseModel):
    traits: dict[str, float] = Field(default_factory=dict)
    archetype: str | None = None
