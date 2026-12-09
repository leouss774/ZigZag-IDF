from pydantic import BaseModel, Field


class POI(BaseModel):
    id: str
    name: str
    latitude: float
    longitude: float
    tags: list[str] = Field(default_factory=list)
