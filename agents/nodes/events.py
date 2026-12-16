"""Agent de recherche d'événements datés (Paris Open Data & OpenAgenda IDF)."""

from __future__ import annotations

from typing import Any

from agents.tools.places_client import PlacesClient
from backend.app.core.cache import get_cache
from backend.app.db.session import SessionLocal


async def run_events(
    state: dict[str, Any],
    *,
    places_client: PlacesClient | None = None,
) -> dict[str, Any]:
    """Fetch dated cultural events in Paris and across Île-de-France."""
    trip = state.get("trip_config") or {}
    hard = trip.get("hard_constraints") or {}
    target_date = trip.get("date")
    departments = trip.get("departments") or ["75"]
    require_pmr = bool(hard.get("pmr", False))

    client = places_client or PlacesClient(session_factory=SessionLocal, cache=get_cache())
    events: list[dict[str, Any]] = []
    errors: list[str] = list(state.get("errors") or [])

    if "75" in departments:
        paris_res = await client.fetch_paris_events(limit=10, pmr_only=require_pmr)
        events.extend(paris_res.get("events", []))
        if paris_res.get("uncertainty_reason"):
            errors.append(str(paris_res["uncertainty_reason"]))

    for dept in departments:
        if dept == "75":
            continue
        idf_res = await client.fetch_idf_events(
            department=str(dept), target_date=target_date, limit=10
        )
        events.extend(idf_res.get("events", []))
        if idf_res.get("uncertainty_reason"):
            errors.append(str(idf_res["uncertainty_reason"]))

    return {"events": events, "errors": errors}
