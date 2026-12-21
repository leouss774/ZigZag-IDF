"""Agent de découverte de lieux (musées, monuments, parcs, activités)."""

from __future__ import annotations

from typing import Any

from agents.tools.places_client import PlacesClient
from backend.app.core.cache import get_cache
from backend.app.db.session import SessionLocal

DISCOVERY_CATEGORIES: tuple[str, ...] = (
    "museum",
    "monument",
    "park_garden",
    "viewpoint",
    "activity",
    "market_shopping",
)


def run_poi_discovery(
    state: dict[str, Any],
    *,
    places_client: PlacesClient | None = None,
    limit: int = 30,
    prefer_images: bool = False,
) -> dict[str, Any]:
    """Fetch candidate cultural, nature, and leisure POIs from PostGIS/pgvector."""
    trip = state.get("trip_config") or {}
    context = state.get("context") or {}
    hard = trip.get("hard_constraints") or {}

    lat = trip.get("start_latitude", 48.8566)
    lon = trip.get("start_longitude", 2.3522)
    radius_m = float(trip.get("search_radius_m", 6000.0))
    departments = trip.get("departments")
    require_pmr = bool(hard.get("pmr", False))
    indoor_only = bool(context.get("is_rainy", False))
    query_text = trip.get("query_text")

    client = places_client or PlacesClient(session_factory=SessionLocal, cache=get_cache())
    if query_text:
        found = client.search_pois_semantic(
            query_text=str(query_text),
            latitude=lat,
            longitude=lon,
            radius_m=radius_m,
            categories=DISCOVERY_CATEGORIES,
            require_pmr=require_pmr,
            indoor_only=indoor_only,
            limit=limit,
        )
    else:
        found = client.search_pois(
            latitude=lat,
            longitude=lon,
            radius_m=radius_m,
            categories=DISCOVERY_CATEGORIES,
            departments=departments,
            require_pmr=require_pmr,
            indoor_only=indoor_only,
            limit=limit,
            prefer_images=prefer_images,
        )

    existing = {str(p["id"]): p for p in state.get("pois", []) if "id" in p}
    for item in found:
        existing[str(item["id"])] = item
    return {"pois": list(existing.values())}
