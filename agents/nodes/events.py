"""Event search tool: dated events (Paris Open Data, OpenAgenda IDF) as plan candidates."""

from datetime import date
from typing import Any

from agents.tools.geo_utils import haversine_meters
from agents.tools.places_client import PlacesClient
from backend.app.core.cache import get_cache
from backend.app.db.session import SessionLocal

# The sources give no visit length: a fixed estimate, and no opening hours.
EVENT_DURATION_MIN = 90
EVENT_RADIUS_M = 6000.0
MAX_EVENTS = 3
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def _sessions_on(event: dict[str, Any], day: str) -> list[list[str]] | None:
    """``[start, end]`` times of the sessions held on ``day``; ``None`` if unpublished."""
    raw = str(event.get("occurrences") or "")
    if not raw:
        return None
    sessions = []
    for pair in raw.split(";"):
        start, _, end = pair.partition("_")
        if start[:10] == day and end:
            # A session ending after midnight is cut at the end of the day.
            sessions.append([start[11:16], end[11:16] if end[:10] == day else "24:00"])
    return sessions


def _minutes(hhmm: str) -> int:
    return int(hhmm[:2]) * 60 + int(hhmm[3:5])


def _event_as_poi(event: dict[str, Any], day: str) -> dict[str, Any]:
    sessions = _sessions_on(event, day)
    duration = EVENT_DURATION_MIN
    hours = None
    if sessions:
        longest = max(_minutes(end) - _minutes(start) for start, end in sessions)
        duration = max(15, min(EVENT_DURATION_MIN, longest))
        hours = {"parsed": True, WEEKDAYS[date.fromisoformat(day).weekday()]: sessions}
    return {
        "id": event["id"],
        "name": event["title"],
        "category": "event",
        "latitude": event["latitude"],
        "longitude": event["longitude"],
        "address": event.get("address"),
        "typical_duration_min": duration,
        "price_eur": 0.0 if event.get("price_type") == "gratuit" else None,
        "tags": [],
        "dietary_tags": {},
        "accessibility": {"pmr": event.get("pmr")},
        "opening_hours": hours,
        "source": event.get("source"),
    }


def _is_on(event: dict[str, Any], day: str) -> bool:
    start = str(event.get("date_start") or "")[:10]
    end = str(event.get("date_end") or start)[:10]
    return bool(start) and start <= day <= end


async def run_events(
    state: dict[str, Any],
    *,
    places_client: PlacesClient | None = None,
) -> dict[str, Any]:
    """Add to ``pois`` the events running on the trip date, near the accommodation."""
    trip = state.get("trip_config") or {}
    day = trip.get("date")
    pois = list(state.get("pois") or [])
    if not day:
        return {"pois": pois, "events": []}
    hard = trip.get("hard_constraints") or {}
    departments = trip.get("departments") or ["75"]
    radius_m = float(trip.get("search_radius_m") or EVENT_RADIUS_M)
    lat = float(trip.get("start_latitude", 48.8566))
    lon = float(trip.get("start_longitude", 2.3522))

    client = places_client or PlacesClient(session_factory=SessionLocal, cache=get_cache())
    found: list[dict[str, Any]] = []
    errors: list[str] = list(state.get("errors") or [])
    for dept in departments:
        if dept == "75":
            result = await client.fetch_paris_events(
                limit=50, target_date=day, pmr_only=bool(hard.get("pmr", False))
            )
        else:
            result = await client.fetch_idf_events(department=str(dept), target_date=day, limit=50)
        found.extend(result.get("events", []))
        if result.get("uncertainty_reason"):
            errors.append(str(result["uncertainty_reason"]))

    nearby = [
        event
        for event in found
        if event.get("latitude") is not None
        and event.get("longitude") is not None
        and _is_on(event, day)
        # Published sessions, but none that day.
        and _sessions_on(event, day) != []
        and haversine_meters(lat, lon, event["latitude"], event["longitude"]) <= radius_m
    ][:MAX_EVENTS]
    known = {str(p.get("id")) for p in pois}
    pois.extend(_event_as_poi(e, day) for e in nearby if e["id"] not in known)
    return {"pois": pois, "events": nearby, "errors": errors}
