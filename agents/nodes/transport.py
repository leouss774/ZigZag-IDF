"""Agent de recherche de transport et matrice de temps de trajet."""

from __future__ import annotations

import asyncio
from typing import Any

from agents.tools.geo_utils import estimate_walk_minutes, haversine_meters
from agents.tools.prim_client import PrimClient
from backend.app.core.cache import get_cache
from backend.app.db.session import SessionLocal

# Journey lookups in flight at once.
MAX_PARALLEL_JOURNEYS = 8


async def run_transport(
    state: dict[str, Any],
    *,
    prim_client: PrimClient | None = None,
) -> dict[str, Any]:
    """Compute pairwise travel-time matrix (depot + POIs) via PRIM/GTFS/Haversine."""
    trip = state.get("trip_config") or {}
    hard = trip.get("hard_constraints") or {}
    pois = list(state.get("pois") or [])
    wheelchair = bool(hard.get("pmr", False))

    depot_lat = float(trip.get("start_latitude", 48.8566))
    depot_lon = float(trip.get("start_longitude", 2.3522))

    points: list[tuple[float, float]] = [(depot_lat, depot_lon)]
    for p in pois:
        points.append((float(p["latitude"]), float(p["longitude"])))

    n = len(points)
    matrix: list[list[int]] = [[0] * n for _ in range(n)]
    client = prim_client or PrimClient(cache=get_cache(), session_factory=SessionLocal)

    # Query PRIM for depot <-> POI legs; use fast Haversine/transit estimate for POI <-> POI
    # to respect PRIM daily rate limits when N is large.
    limit = asyncio.Semaphore(MAX_PARALLEL_JOURNEYS)

    async def fill_from_journey(i: int, j: int) -> None:
        async with limit:
            res = await client.search_journey(
                origin_lat=points[i][0],
                origin_lon=points[i][1],
                dest_lat=points[j][0],
                dest_lon=points[j][1],
                wheelchair=wheelchair,
            )
        matrix[i][j] = res.duration_minutes

    journeys = []
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            if i == 0 or j == 0:
                journeys.append(fill_from_journey(i, j))
            else:
                dist_m = haversine_meters(*points[i], *points[j])
                if dist_m <= 1200:
                    matrix[i][j] = estimate_walk_minutes(dist_m)
                else:
                    matrix[i][j] = max(8, int((dist_m * 1.25 / 1000.0) / 22.0 * 60.0) + 6)
    await asyncio.gather(*journeys)

    return {"travel_matrix_min": matrix}
