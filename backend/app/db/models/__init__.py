"""Modèles SQLAlchemy."""

from backend.app.db.base import Base
from backend.app.db.models.plan import PlanRecord
from backend.app.db.models.poi import POIRecord
from backend.app.db.models.profile import SwipeEventRecord, UserProfileRecord
from backend.app.db.models.transit import (
    GtfsCalendar,
    GtfsCalendarDate,
    GtfsRoute,
    GtfsStop,
    GtfsStopTime,
    GtfsTrip,
)

__all__ = [
    "Base",
    "GtfsCalendar",
    "GtfsCalendarDate",
    "GtfsRoute",
    "GtfsStop",
    "GtfsStopTime",
    "GtfsTrip",
    "POIRecord",
    "PlanRecord",
    "SwipeEventRecord",
    "UserProfileRecord",
]
