from pydantic import BaseModel

from shared.schemas.poi import POI


class Card(BaseModel):
    poi: POI
    explanation: str = ""
