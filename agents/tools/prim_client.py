"""Client du service de transport Île-de-France Mobilités (PRIM) avec cache et fallback."""

from __future__ import annotations

import logging
import math
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import httpx
from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from agents.tools.geo_utils import estimate_walk_minutes, haversine_meters
from backend.app.config import settings
from backend.app.core.cache import RedisCache, build_cache_key, hash_params
from backend.app.db.repositories.transit_repo import (
    find_nearest_stops,
    get_next_departures,
    seconds_since_midnight,
)

logger = logging.getLogger(__name__)


class TransitLeg(BaseModel):
    """Single multimodal segment inside an Île-de-France journey."""

    mode: str
    line_code: str | None = None
    from_name: str | None = None
    to_name: str | None = None
    duration_minutes: int
    departure_time: str | None = None
    arrival_time: str | None = None


class JourneyResult(BaseModel):
    """Grounded journey estimate returned by PRIM or fallback layers."""

    duration_minutes: int
    walking_minutes: int = 0
    transfers: int = 0
    legs: list[TransitLeg] = Field(default_factory=list)
    accessibility_ok: bool | None = None
    disruptions: list[str] = Field(default_factory=list)
    source: str = "prim"
    is_fallback: bool = False
    is_stale: bool = False
    uncertainty_reason: str | None = None
    last_verified: datetime = Field(default_factory=lambda: datetime.now(UTC))


def _time_bucket(dt: datetime) -> str:
    """Bucket departure datetime into 15-minute intervals for cache sharing."""
    minute_bucket = (dt.minute // 15) * 15
    return dt.strftime(f"%Y%m%d%H{minute_bucket:02d}")


def _parse_navitia_journey(payload: dict[str, Any]) -> JourneyResult | None:
    """Parse a Navitia /journeys response from PRIM into JourneyResult."""
    journeys = payload.get("journeys")
    if not isinstance(journeys, list) or not journeys:
        return None
    best = journeys[0]
    duration_sec = int(best.get("duration", 0))
    duration_min = max(1, math.ceil(duration_sec / 60))

    legs: list[TransitLeg] = []
    walking_sec = 0
    transfers = max(0, int(best.get("nb_transfers", 0)))

    for section in best.get("sections", []):
        sec_type = section.get("type", "")
        sec_dur_sec = int(section.get("duration", 0))
        sec_dur_min = max(1, math.ceil(sec_dur_sec / 60)) if sec_dur_sec > 0 else 0
        if sec_type in {"street_network", "transfer", "crow_fly"}:
            walking_sec += sec_dur_sec
            mode = "walk"
        elif sec_type == "public_transport":
            display = section.get("display_informations") or {}
            mode = str(display.get("commercial_mode") or "transit").lower()
        else:
            continue

        display = section.get("display_informations") or {}
        from_obj = section.get("from") or {}
        to_obj = section.get("to") or {}
        legs.append(
            TransitLeg(
                mode=mode,
                line_code=display.get("code") or display.get("label"),
                from_name=from_obj.get("name"),
                to_name=to_obj.get("name"),
                duration_minutes=sec_dur_min,
                departure_time=section.get("departure_date_time"),
                arrival_time=section.get("arrival_date_time"),
            )
        )

    return JourneyResult(
        duration_minutes=duration_min,
        walking_minutes=math.ceil(walking_sec / 60) if walking_sec > 0 else 0,
        transfers=transfers,
        legs=legs,
        source="prim",
        is_fallback=False,
        is_stale=False,
    )


def _haversine_fallback_journey(
    origin_lat: float,
    origin_lon: float,
    dest_lat: float,
    dest_lon: float,
    reason: str,
) -> JourneyResult:
    """Compute a deterministic walking/transit fallback estimate flagged as uncertain."""
    dist_m = haversine_meters(origin_lat, origin_lon, dest_lat, dest_lon)
    if dist_m <= 1200:
        walk_min = estimate_walk_minutes(dist_m)
        return JourneyResult(
            duration_minutes=walk_min,
            walking_minutes=walk_min,
            transfers=0,
            legs=[TransitLeg(mode="walk", duration_minutes=walk_min)],
            source="haversine_fallback",
            is_fallback=True,
            uncertainty_reason=reason,
        )

    # Approximate IDF urban transit speed (~22 km/h effective + 8 min access/wait)
    transit_min = max(10, math.ceil((dist_m * 1.25 / 1000.0) / 22.0 * 60.0) + 8)
    walk_access_min = 8
    return JourneyResult(
        duration_minutes=transit_min,
        walking_minutes=walk_access_min,
        transfers=1 if dist_m > 4000 else 0,
        legs=[
            TransitLeg(mode="walk", duration_minutes=4),
            TransitLeg(mode="transit_estimate", duration_minutes=max(4, transit_min - 8)),
            TransitLeg(mode="walk", duration_minutes=4),
        ],
        source="haversine_fallback",
        is_fallback=True,
        uncertainty_reason=reason,
    )


def _gtfs_fallback_journey(
    session: Session,
    origin_lat: float,
    origin_lon: float,
    dest_lat: float,
    dest_lon: float,
    departure_dt: datetime,
    wheelchair: bool,
    reason: str,
) -> JourneyResult | None:
    """Estimate transit journey grounded in local GTFS stops & departures when available."""
    origin_stops = find_nearest_stops(
        session,
        latitude=origin_lat,
        longitude=origin_lon,
        radius_m=800.0,
        require_pmr=wheelchair,
        limit=3,
    )
    dest_stops = find_nearest_stops(
        session,
        latitude=dest_lat,
        longitude=dest_lon,
        radius_m=800.0,
        require_pmr=wheelchair,
        limit=3,
    )
    if not origin_stops or not dest_stops:
        return None

    o_stop = origin_stops[0]
    d_stop = dest_stops[0]
    dep_sec = seconds_since_midnight(departure_dt)
    departures = get_next_departures(
        session,
        stop_id=o_stop["stop_id"],
        target_date=departure_dt.date(),
        after_seconds=dep_sec,
        limit=3,
    )

    walk_in = estimate_walk_minutes(o_stop["distance_m"])
    walk_out = estimate_walk_minutes(d_stop["distance_m"])
    stop_dist_m = haversine_meters(
        o_stop["latitude"], o_stop["longitude"], d_stop["latitude"], d_stop["longitude"]
    )
    ride_min = max(4, math.ceil((stop_dist_m * 1.2 / 1000.0) / 25.0 * 60.0))

    wait_min = 4
    line_code: str | None = None
    if departures:
        first_dep = departures[0]
        wait_min = max(1, math.ceil((first_dep["departure_seconds"] - dep_sec) / 60))
        wait_min = min(wait_min, 20)
        line_code = first_dep["route_short_name"]

    total_min = walk_in + wait_min + ride_min + walk_out
    legs = [
        TransitLeg(mode="walk", to_name=o_stop["stop_name"], duration_minutes=walk_in),
        TransitLeg(
            mode="transit",
            line_code=line_code,
            from_name=o_stop["stop_name"],
            to_name=d_stop["stop_name"],
            duration_minutes=wait_min + ride_min,
        ),
        TransitLeg(mode="walk", from_name=d_stop["stop_name"], duration_minutes=walk_out),
    ]
    return JourneyResult(
        duration_minutes=total_min,
        walking_minutes=walk_in + walk_out,
        transfers=0 if line_code else 1,
        legs=legs,
        accessibility_ok=True if wheelchair else None,
        source="gtfs_fallback",
        is_fallback=True,
        uncertainty_reason=f"{reason} (grounded via GTFS stops)",
    )


class PrimClient:
    """Async IDFM PRIM client with Redis cache, GTFS fallback, and Haversine fallback."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        cache: RedisCache | None = None,
        session_factory: Callable[[], Session] | None = None,
        timeout_seconds: float = 8.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.api_key = api_key if api_key is not None else settings.idfm_api_key
        self.base_url = (base_url or settings.idfm_prim_base_url).rstrip("/")
        self.cache = cache
        self.session_factory = session_factory
        self.timeout_seconds = timeout_seconds
        self._transport = transport

    def _fallback_from_gtfs_or_haversine(
        self,
        *,
        origin_lat: float,
        origin_lon: float,
        dest_lat: float,
        dest_lon: float,
        departure_dt: datetime,
        wheelchair: bool,
        reason: str,
    ) -> JourneyResult:
        if self.session_factory is not None:
            try:
                with self.session_factory() as session:
                    gtfs_res = _gtfs_fallback_journey(
                        session,
                        origin_lat,
                        origin_lon,
                        dest_lat,
                        dest_lon,
                        departure_dt,
                        wheelchair,
                        reason,
                    )
                    if gtfs_res is not None:
                        return gtfs_res
            except (SQLAlchemyError, OSError, ValueError) as exc:
                logger.warning("GTFS fallback lookup failed: %s", exc)
        return _haversine_fallback_journey(
            origin_lat, origin_lon, dest_lat, dest_lon, reason=reason
        )

    async def search_journey(
        self,
        *,
        origin_lat: float,
        origin_lon: float,
        dest_lat: float,
        dest_lon: float,
        departure_dt: datetime | None = None,
        wheelchair: bool = False,
    ) -> JourneyResult:
        """Query PRIM for a multimodal journey, falling back to stale cache or Haversine."""
        dt = departure_dt or datetime.now(UTC)
        cache_key = build_cache_key(
            "prim",
            "journey",
            hash_params(
                {
                    "olat": round(origin_lat, 4),
                    "olon": round(origin_lon, 4),
                    "dlat": round(dest_lat, 4),
                    "dlon": round(dest_lon, 4),
                    "bucket": _time_bucket(dt),
                    "wheelchair": wheelchair,
                }
            ),
        )

        if self.cache is not None:
            cached = self.cache.get_with_stale(cache_key)
            if cached is not None and not cached.is_stale:
                return JourneyResult.model_validate(cached.value)

        if not self.api_key:
            if self.cache is not None:
                stale = self.cache.get_with_stale(cache_key)
                if stale is not None:
                    result = JourneyResult.model_validate(stale.value)
                    return result.model_copy(
                        update={
                            "is_stale": True,
                            "is_fallback": True,
                            "uncertainty_reason": "IDFM_API_KEY missing; served stale cache",
                        }
                    )
            return self._fallback_from_gtfs_or_haversine(
                origin_lat=origin_lat,
                origin_lon=origin_lon,
                dest_lat=dest_lat,
                dest_lon=dest_lon,
                departure_dt=dt,
                wheelchair=wheelchair,
                reason="IDFM_API_KEY missing; using local fallback estimate",
            )

        params: dict[str, Any] = {
            "from": f"{origin_lon:.6f};{origin_lat:.6f}",
            "to": f"{dest_lon:.6f};{dest_lat:.6f}",
            "datetime": dt.strftime("%Y%m%dT%H%M%S"),
        }
        if wheelchair:
            params["wheelchair"] = "true"

        headers = {"apikey": self.api_key, "Accept": "application/json"}
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds, transport=self._transport
            ) as client:
                response = await client.get(
                    f"{self.base_url}/v2/navitia/journeys",
                    params=params,
                    headers=headers,
                )
                response.raise_for_status()
                parsed = _parse_navitia_journey(response.json())
                if parsed is not None:
                    if self.cache is not None:
                        self.cache.set_with_stale(
                            cache_key,
                            parsed.model_dump(mode="json"),
                            ttl_seconds=settings.cache_ttl_journey_seconds,
                        )
                    return parsed
                reason = "PRIM returned no matching journeys; using distance estimate"
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("PRIM journey lookup failed: %s", exc)
            reason = f"PRIM API error ({type(exc).__name__}); fallback used"

        if self.cache is not None:
            stale = self.cache.get_with_stale(cache_key)
            if stale is not None:
                result = JourneyResult.model_validate(stale.value)
                return result.model_copy(
                    update={
                        "is_stale": True,
                        "is_fallback": True,
                        "uncertainty_reason": f"{reason} (stale cached journey)",
                    }
                )
        return self._fallback_from_gtfs_or_haversine(
            origin_lat=origin_lat,
            origin_lon=origin_lon,
            dest_lat=dest_lat,
            dest_lon=dest_lon,
            departure_dt=dt,
            wheelchair=wheelchair,
            reason=reason,
        )

    async def get_line_disruptions(self, line_id: str | None = None) -> dict[str, Any]:
        """Fetch current IDFM disruptions with Redis cache and stale fallback."""
        cache_key = build_cache_key("prim", "disruptions", line_id or "all")
        if self.cache is not None:
            cached = self.cache.get_with_stale(cache_key)
            if cached is not None and not cached.is_stale:
                return dict(cached.value)

        if not self.api_key:
            return {
                "disruptions": [],
                "is_fallback": True,
                "is_stale": False,
                "uncertainty_reason": "IDFM_API_KEY missing; live disruptions unavailable",
            }

        path = (
            f"/v2/navitia/lines/{line_id}/disruptions"
            if line_id
            else "/v2/navitia/disruptions"
        )
        headers = {"apikey": self.api_key, "Accept": "application/json"}
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds, transport=self._transport
            ) as client:
                response = await client.get(f"{self.base_url}{path}", headers=headers)
                response.raise_for_status()
                payload = response.json()
                disruptions = [
                    {
                        "id": d.get("id"),
                        "severity": (d.get("severity") or {}).get("name"),
                        "status": d.get("status"),
                        "messages": [
                            m.get("text")
                            for m in d.get("messages", [])
                            if isinstance(m, dict) and m.get("text")
                        ],
                    }
                    for d in payload.get("disruptions", [])
                    if isinstance(d, dict)
                ]
                result = {
                    "disruptions": disruptions,
                    "is_fallback": False,
                    "is_stale": False,
                    "uncertainty_reason": None,
                }
                if self.cache is not None:
                    self.cache.set_with_stale(
                        cache_key,
                        result,
                        ttl_seconds=settings.cache_ttl_disruptions_seconds,
                    )
                return result
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("PRIM disruptions lookup failed: %s", exc)
            if self.cache is not None:
                stale = self.cache.get_with_stale(cache_key)
                if stale is not None:
                    data = dict(stale.value)
                    data["is_stale"] = True
                    data["is_fallback"] = True
                    data["uncertainty_reason"] = "PRIM API unavailable; served stale disruptions"
                    return data
            return {
                "disruptions": [],
                "is_fallback": True,
                "is_stale": False,
                "uncertainty_reason": f"PRIM API error ({type(exc).__name__})",
            }
