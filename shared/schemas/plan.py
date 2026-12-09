from pydantic import BaseModel


class PlanStep(BaseModel):
    poi_id: str
    start_time: str
    end_time: str
    activity: str | None = None
