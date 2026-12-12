"""Agent de recherche de restauration sous contraintes diététiques strictes."""

from __future__ import annotations

from typing import Any

from agents.tools.places_client import PlacesClient
from backend.app.core.cache import get_cache
from backend.app.db.session import SessionLocal

DINING_CATEGORIES: tuple[str, ...] = ("restaurant", "cafe_bakery", "bar_nightlife")


def run_dining(
    state: dict[str, Any],
    *,
    places_client: PlacesClient | None = None,
) -> dict[str, Any]:
    """Fetch dining POIs enforcing hard dietary (halal, vegan, etc.) and PMR filters."""
    trip = state.get("trip_config") or {}
    hard = trip.get("hard_constraints") or {}

    lat = trip.get("start_latitude", 48.8566)
    lon = trip.get("start_longitude", 2.3522)
    radius_m = float(trip.get("search_radius_m", 5000.0))
    dietary: list[str] = list(hard.get("dietary") or [])
    require_pmr = bool(hard.get("pmr", False))

    categories = list(DINING_CATEGORIES)
    if "no_alcohol" in dietary and "bar_nightlife" in categories:
        categories.remove("bar_nightlife")

    client = places_client or PlacesClient(session_factory=SessionLocal, cache=get_cache())
    found = client.search_pois(
        latitude=lat,
        longitude=lon,
        radius_m=radius_m,
        categories=categories,
        departments=trip.get("departments"),
        dietary_constraints=dietary,
        require_pmr=require_pmr,
        limit=25,
    )

    existing = {str(p["id"]): p for p in state.get("pois", []) if "id" in p}
    for item in found:
        existing[str(item["id"])] = item
    return {"pois": list(existing.values())}
