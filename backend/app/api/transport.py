"""Routes de transport (PRIM, GTFS PostGIS et perturbations)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from agents.tools.prim_client import JourneyResult, PrimClient
from backend.app.core.cache import get_cache
from backend.app.db.repositories.transit_repo import find_nearest_stops
from backend.app.db.session import SessionLocal, get_db

router = APIRouter(prefix="/transport", tags=["transport"])


def get_prim_client() -> PrimClient:
    """Dependency provider for PrimClient backed by Redis cache and GTFS fallback."""
    return PrimClient(cache=get_cache(), session_factory=SessionLocal)


@router.get("/journey", response_model=JourneyResult)
async def search_journey(
    prim_client: Annotated[PrimClient, Depends(get_prim_client)],
    origin_lat: float = Query(..., ge=-90.0, le=90.0),
    origin_lon: float = Query(..., ge=-180.0, le=180.0),
    dest_lat: float = Query(..., ge=-90.0, le=90.0),
    dest_lon: float = Query(..., ge=-180.0, le=180.0),
    wheelchair: bool = Query(False),
) -> JourneyResult:
    """Compute a multimodal Île-de-France journey with cache and fallback flags."""
    return await prim_client.search_journey(
        origin_lat=origin_lat,
        origin_lon=origin_lon,
        dest_lat=dest_lat,
        dest_lon=dest_lon,
        wheelchair=wheelchair,
    )


@router.get("/disruptions")
async def get_disruptions(
    prim_client: Annotated[PrimClient, Depends(get_prim_client)],
    line_id: str | None = Query(default=None),
) -> dict[str, Any]:
    """Fetch current IDFM transit disruptions."""
    return await prim_client.get_line_disruptions(line_id=line_id)


@router.get("/stops/nearby")
def get_nearby_stops(
    db: Annotated[Session, Depends(get_db)],
    latitude: float = Query(..., ge=-90.0, le=90.0),
    longitude: float = Query(..., ge=-180.0, le=180.0),
    radius_m: float = Query(800.0, gt=0.0, le=5000.0),
    require_pmr: bool = Query(False),
    limit: int = Query(8, ge=1, le=30),
) -> dict[str, Any]:
    """Find nearest GTFS transit stops in PostGIS."""
    stops = find_nearest_stops(
        db,
        latitude=latitude,
        longitude=longitude,
        radius_m=radius_m,
        require_pmr=require_pmr,
        limit=limit,
    )
    return {"stops": stops}
