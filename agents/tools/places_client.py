"""Client de recherche de lieux (PostGIS/pgvector) et d'événements IDF."""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from typing import Any

import httpx
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.core.cache import RedisCache, build_cache_key, hash_params
from backend.app.db.repositories.poi_repo import search_pois, search_pois_semantic

logger = logging.getLogger(__name__)

PARIS_EVENTS_URL = (
    "https://opendata.paris.fr/api/explore/v2.1/catalog/datasets/"
    "que-faire-a-paris-/records"
)
IDF_OPENAGENDA_URL = (
    "https://data.iledefrance.fr/api/explore/v2.1/catalog/datasets/"
    "evenements-publics-cibul/records"
)

_DEPT_NAME_BY_CODE: dict[str, str] = {
    "75": "Paris",
    "77": "Seine-et-Marne",
    "78": "Yvelines",
    "91": "Essonne",
    "92": "Hauts-de-Seine",
    "93": "Seine-Saint-Denis",
    "94": "Val-de-Marne",
    "95": "Val-d'Oise",
}


class EventItem(BaseModel):
    """Normalized seasonal or cultural event from Paris Open Data or IDF OpenAgenda."""

    id: str
    title: str
    category: str | None = None
    lead_text: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    address: str | None = None
    postal_code: str | None = None
    date_start: str | None = None
    date_end: str | None = None
    # Sessions as "start_end" ISO pairs separated by ";" (Paris only).
    occurrences: str | None = None
    price_type: str | None = None
    pmr: bool | None = None
    url: str | None = None
    source: str = "paris_open_data"
    license: str = "Licence Ouverte / Open Licence 2.0 (Ville de Paris)"
    last_verified: datetime = Field(default_factory=lambda: datetime.now(UTC))


def _parse_paris_event(record: dict[str, Any]) -> EventItem | None:
    event_id = str(record.get("id") or "").strip()
    title = str(record.get("title") or "").strip()
    if not event_id or not title:
        return None

    lat_lon = record.get("lat_lon") or {}
    lat = lat_lon.get("lat") if isinstance(lat_lon, dict) else None
    lon = lat_lon.get("lon") if isinstance(lat_lon, dict) else None

    addr_parts = [
        record.get("address_name"),
        record.get("address_street"),
        record.get("address_zipcode"),
        record.get("address_city"),
    ]
    address = ", ".join(str(p).strip() for p in addr_parts if p) or None

    pmr_raw = record.get("pmr")
    pmr = bool(pmr_raw) if pmr_raw is not None else None

    return EventItem(
        id=f"qfap:{event_id}",
        title=title,
        category=record.get("category"),
        lead_text=record.get("lead_text"),
        latitude=float(lat) if lat is not None else None,
        longitude=float(lon) if lon is not None else None,
        address=address,
        postal_code=record.get("address_zipcode"),
        date_start=record.get("date_start"),
        date_end=record.get("date_end"),
        occurrences=record.get("occurrences"),
        price_type=record.get("price_type"),
        pmr=pmr,
        url=record.get("url"),
    )


def _parse_idf_openagenda_event(record: dict[str, Any]) -> EventItem | None:
    uid = str(record.get("uid") or "").strip()
    title = str(record.get("title_fr") or "").strip()
    if not uid or not title:
        return None

    coords = record.get("location_coordinates") or {}
    lat = coords.get("lat") if isinstance(coords, dict) else None
    lon = coords.get("lon") if isinstance(coords, dict) else None

    acc = record.get("accessibility")
    pmr: bool | None = None
    if isinstance(acc, list):
        pmr = "mi" in acc or "pmr" in [str(x).lower() for x in acc]
    elif isinstance(acc, str) and acc.strip():
        pmr = "mi" in acc.lower() or "moteur" in acc.lower()

    conditions = str(record.get("conditions_fr") or "").lower()
    price_type = "gratuit" if "gratuit" in conditions else None

    return EventItem(
        id=f"oa:{uid}",
        title=title,
        category=record.get("category"),
        lead_text=record.get("description_fr"),
        latitude=float(lat) if lat is not None else None,
        longitude=float(lon) if lon is not None else None,
        address=record.get("location_address"),
        postal_code=record.get("location_postalcode"),
        date_start=record.get("firstdate_begin"),
        date_end=record.get("lastdate_end"),
        price_type=price_type,
        pmr=pmr,
        url=record.get("canonicalurl"),
        source="openagenda_idf",
        license="Licence Ouverte / Open Licence 2.0 (Région Île-de-France / OpenAgenda)",
    )


class PlacesClient:
    """Unified search over PostgreSQL/PostGIS POIs and Île-de-France events."""

    def __init__(
        self,
        session_factory: Callable[[], Session],
        cache: RedisCache | None = None,
        events_url: str = PARIS_EVENTS_URL,
        idf_events_url: str = IDF_OPENAGENDA_URL,
        timeout_seconds: float = 10.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.session_factory = session_factory
        self.cache = cache
        self.events_url = events_url
        self.idf_events_url = idf_events_url
        self.timeout_seconds = timeout_seconds
        self._transport = transport

    def search_pois(
        self,
        *,
        latitude: float | None = None,
        longitude: float | None = None,
        radius_m: float = 3000.0,
        categories: Sequence[str] | None = None,
        departments: Sequence[str] | None = None,
        dietary_constraints: Sequence[str] | None = None,
        require_pmr: bool = False,
        indoor_only: bool = False,
        limit: int = 50,
        prefer_images: bool = False,
    ) -> list[dict[str, Any]]:
        """Query PostGIS POIs with Redis cache and hard dietary/PMR constraints."""
        with self.session_factory() as session:
            return search_pois(
                session,
                latitude=latitude,
                longitude=longitude,
                radius_m=radius_m,
                categories=categories,
                departments=departments,
                dietary_constraints=dietary_constraints,
                require_pmr=require_pmr,
                indoor_only=indoor_only,
                limit=limit,
                prefer_images=prefer_images,
                cache=self.cache,
            )

    def search_pois_semantic(
        self,
        *,
        query_text: str,
        latitude: float | None = None,
        longitude: float | None = None,
        radius_m: float = 5000.0,
        categories: Sequence[str] | None = None,
        dietary_constraints: Sequence[str] | None = None,
        require_pmr: bool = False,
        indoor_only: bool = False,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        """Query PostGIS + pgvector semantic similarity under hard constraints."""
        with self.session_factory() as session:
            return search_pois_semantic(
                session,
                query_text=query_text,
                latitude=latitude,
                longitude=longitude,
                radius_m=radius_m,
                categories=categories,
                dietary_constraints=dietary_constraints,
                require_pmr=require_pmr,
                indoor_only=indoor_only,
                limit=limit,
                cache=self.cache,
            )

    async def fetch_paris_events(
        self,
        *,
        limit: int = 20,
        free_only: bool = False,
        pmr_only: bool = False,
        target_date: str | None = None,
    ) -> dict[str, Any]:
        """Fetch live cultural events from Que Faire à Paris with Redis cache & fallback."""
        cache_key = build_cache_key(
            "events",
            "paris",
            hash_params(
                {"limit": limit, "free": free_only, "pmr": pmr_only, "date": target_date}
            ),
        )
        if self.cache is not None:
            cached = self.cache.get_with_stale(cache_key)
            if cached is not None and not cached.is_stale:
                return dict(cached.value)

        where_clauses: list[str] = []
        if free_only:
            where_clauses.append('price_type = "gratuit"')
        if pmr_only:
            where_clauses.append("pmr = 1")
        if target_date:
            where_clauses.append(
                f'date_start <= "{target_date}T23:59:59Z" AND date_end >= "{target_date}T00:00:00Z"'
            )

        params: dict[str, Any] = {"limit": limit}
        if where_clauses:
            params["where"] = " AND ".join(where_clauses)

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds, transport=self._transport
            ) as client:
                response = await client.get(self.events_url, params=params)
                response.raise_for_status()
                payload = response.json()

            events: list[dict[str, Any]] = []
            for rec in payload.get("results", []):
                parsed = _parse_paris_event(rec)
                if parsed is not None:
                    events.append(parsed.model_dump(mode="json"))

            result = {
                "events": events,
                "is_fallback": False,
                "is_stale": False,
                "uncertainty_reason": None,
            }
            if self.cache is not None:
                self.cache.set_with_stale(cache_key, result, ttl_seconds=3600)
            return result
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Paris Open Data events lookup failed: %s", exc)
            if self.cache is not None:
                stale = self.cache.get_with_stale(cache_key)
                if stale is not None:
                    data = dict(stale.value)
                    data["is_stale"] = True
                    data["is_fallback"] = True
                    data["uncertainty_reason"] = "Paris Open Data unavailable; served stale cache"
                    return data
            return {
                "events": [],
                "is_fallback": True,
                "is_stale": False,
                "uncertainty_reason": f"Paris Open Data error ({type(exc).__name__})",
            }

    async def fetch_idf_events(
        self,
        *,
        department: str | None = None,
        target_date: str | None = None,
        limit: int = 20,
    ) -> dict[str, Any]:
        """Fetch IDF events across all 8 departments via Region IDF OpenAgenda dataset."""
        cache_key = build_cache_key(
            "events",
            "idf",
            hash_params(
                {
                    "dept": department or "all",
                    "date": target_date or "any",
                    "limit": limit,
                }
            ),
        )
        if self.cache is not None:
            cached = self.cache.get_with_stale(cache_key)
            if cached is not None and not cached.is_stale:
                return dict(cached.value)

        where_clauses: list[str] = []
        if department and department in _DEPT_NAME_BY_CODE:
            dept_name = _DEPT_NAME_BY_CODE[department]
            where_clauses.append(f'location_department = "{dept_name}"')
        if target_date:
            where_clauses.append(
                f'firstdate_begin <= "{target_date}T23:59:59Z" '
                f'AND lastdate_end >= "{target_date}T00:00:00Z"'
            )

        params: dict[str, Any] = {"limit": limit, "order_by": "firstdate_begin DESC"}
        if where_clauses:
            params["where"] = " AND ".join(where_clauses)

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds, transport=self._transport
            ) as client:
                response = await client.get(self.idf_events_url, params=params)
                response.raise_for_status()
                payload = response.json()

            events: list[dict[str, Any]] = []
            for rec in payload.get("results", []):
                parsed = _parse_idf_openagenda_event(rec)
                if parsed is not None:
                    events.append(parsed.model_dump(mode="json"))

            result = {
                "events": events,
                "is_fallback": False,
                "is_stale": False,
                "uncertainty_reason": None,
            }
            if self.cache is not None:
                self.cache.set_with_stale(cache_key, result, ttl_seconds=3600)
            return result
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("IDF OpenAgenda lookup failed: %s", exc)
            if self.cache is not None:
                stale = self.cache.get_with_stale(cache_key)
                if stale is not None:
                    data = dict(stale.value)
                    data["is_stale"] = True
                    data["is_fallback"] = True
                    data["uncertainty_reason"] = (
                        "IDF OpenAgenda unavailable; served stale cache"
                    )
                    return data
            return {
                "events": [],
                "is_fallback": True,
                "is_stale": False,
                "uncertainty_reason": f"IDF OpenAgenda error ({type(exc).__name__})",
            }
