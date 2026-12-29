"""Trip intake: checks and completes the trip request before any agent uses it."""

from typing import Any

from shared.schemas.trip import TripConfig


def trip_intake_node(state: dict[str, Any]) -> dict[str, Any]:
    """Validate ``trip_config``; raises ``pydantic.ValidationError`` on a bad request."""
    trip = TripConfig.model_validate(state.get("trip_config") or {})
    return {"trip_config": trip.model_dump(mode="json", exclude_none=True)}
