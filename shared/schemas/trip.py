from pydantic import BaseModel


class TripConfig(BaseModel):
    start_location: str
    date: str | None = None
    duration_hours: float | None = None
