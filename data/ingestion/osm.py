"""OpenStreetMap (Overpass API / JSON export) ingestion pipeline for Île-de-France."""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from agents.tools.geo_utils import is_in_idf_bbox
from backend.app.config import settings
from data.ingestion.base import AsyncRateLimiter, extract_idf_department
from data.models import IDF_DEPARTMENTS, NormalizedPOI

logger = logging.getLogger(__name__)

OSM_LICENSE = "ODbL-1.0 (OpenStreetMap contributors)"


OSM_OVERPASS_MIRRORS: tuple[str, ...] = (
    "https://overpass-api.de/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
)


def _iso_code(department: str) -> str:
    # Paris is both a city and a department: OSM tags it FR-75C.
    return "FR-75C" if department == "75" else f"FR-{department}"


def build_overpass_queries(department: str, timeout_seconds: int = 45) -> list[str]:
    """Build split Overpass QL queries for an IDF department to avoid gateway timeouts."""
    if department not in IDF_DEPARTMENTS:
        raise ValueError(f"Unsupported Île-de-France department code: {department}")
    header = (
        f"[out:json][timeout:{timeout_seconds}];\n"
        f'area["ISO3166-2"="{_iso_code(department)}"]["admin_level"="6"]->.searchArea;'
    )
    culture_nature = f"""
{header}
(
  nwr["tourism"~"^(museum|attraction|gallery|viewpoint|artwork|theme_park)$"]["name"](area.searchArea);
  nwr["historic"~"^(monument|castle|memorial|archaeological_site|ruins)$"]["name"](area.searchArea);
  nwr["leisure"~"^(park|garden|nature_reserve)$"]["name"](area.searchArea);
);
out center tags;
""".strip()
    dining_events = f"""
{header}
(
  nwr["amenity"~"^(restaurant|cafe|bar|pub|fast_food|ice_cream|theatre|cinema|arts_centre|marketplace)$"]["name"](area.searchArea);
);
out center tags;
""".strip()
    return [culture_nature, dining_events]


def build_overpass_query(department: str, timeout_seconds: int = 60) -> str:
    """Build a single combined Overpass QL query for an IDF department."""
    if department not in IDF_DEPARTMENTS:
        raise ValueError(f"Unsupported Île-de-France department code: {department}")
    return f"""
[out:json][timeout:{timeout_seconds}];
area["ISO3166-2"="{_iso_code(department)}"]["admin_level"="6"]->.searchArea;
(
  nwr["tourism"~"^(museum|attraction|gallery|viewpoint|artwork|theme_park)$"]["name"](area.searchArea);
  nwr["historic"~"^(monument|castle|memorial|archaeological_site|ruins)$"]["name"](area.searchArea);
  nwr["leisure"~"^(park|garden|nature_reserve)$"]["name"](area.searchArea);
  nwr["amenity"~"^(restaurant|cafe|bar|pub|fast_food|ice_cream|theatre|cinema|arts_centre|marketplace)$"]["name"](area.searchArea);
);
out center tags;
""".strip()


def _build_address(tags: dict[str, Any]) -> tuple[str | None, str | None, str | None]:
    housenumber = tags.get("addr:housenumber")
    street = tags.get("addr:street")
    postcode = tags.get("addr:postcode")
    city = tags.get("addr:city")
    street_line = " ".join(p for p in (housenumber, street) if p)
    address = ", ".join(p for p in (street_line, postcode, city) if p) or None
    return address, postcode, city


def _extract_price_from_osm(tags: dict[str, Any]) -> float | None:
    fee = str(tags.get("fee", "")).strip().lower()
    if fee == "no":
        return 0.0
    charge = tags.get("charge")
    if isinstance(charge, str):
        digits = ""
        for ch in charge:
            if ch.isdigit() or ch == ".":
                digits += ch
            elif digits:
                break
        if digits:
            try:
                return float(digits)
            except ValueError:
                return None
    return None


def parse_osm_element(
    element: dict[str, Any],
    *,
    department_hint: str | None = None,
    acquired_at: datetime | None = None,
) -> NormalizedPOI | None:
    """Parse an Overpass API element (node/way/relation) into a NormalizedPOI."""
    if not isinstance(element, dict):
        return None
    tags = element.get("tags")
    if not isinstance(tags, dict):
        return None

    name = str(tags.get("name") or "").strip()
    if not name:
        return None

    lat = element.get("lat")
    lon = element.get("lon")
    if (lat is None or lon is None) and isinstance(element.get("center"), dict):
        lat = element["center"].get("lat")
        lon = element["center"].get("lon")
    if lat is None or lon is None:
        return None

    try:
        latitude = float(lat)
        longitude = float(lon)
    except (TypeError, ValueError):
        return None

    address, postal_code, city = _build_address(tags)
    department = extract_idf_department(postal_code=postal_code, department_hint=department_hint)
    if department is None and not is_in_idf_bbox(latitude, longitude):
        return None

    osm_type = str(element.get("type") or "node")
    osm_id = element.get("id")
    if osm_id is None:
        return None
    source_id = f"{osm_type}/{osm_id}"
    canonical_id = f"osm:{osm_type}:{osm_id}"

    raw_types = [
        f"{k}={tags[k]}"
        for k in ("tourism", "historic", "leisure", "amenity", "cuisine")
        if tags.get(k)
    ]
    indoor_val = str(tags.get("indoor", "")).strip().lower()
    indoor = True if indoor_val == "yes" else (False if indoor_val == "no" else None)

    return NormalizedPOI(
        id=canonical_id,
        name=name,
        latitude=latitude,
        longitude=longitude,
        source="osm",
        source_id=source_id,
        license=OSM_LICENSE,
        last_verified=acquired_at or datetime.now(UTC),
        raw_types=raw_types,
        raw_tags=dict(tags),
        tags=[t.lower() for t in raw_types],
        description=tags.get("description:fr") or tags.get("description"),
        address=address,
        postal_code=postal_code,
        city=city,
        department=department,
        opening_hours_raw=tags.get("opening_hours"),
        opening_hours={"osm": tags["opening_hours"]} if tags.get("opening_hours") else {},
        price_eur=_extract_price_from_osm(tags),
        indoor=indoor,
        sources_provenance={"osm": source_id},
    )


class OsmOverpassClient:
    """Async Overpass API client with split queries, retries, and mirror fallback."""

    def __init__(
        self,
        overpass_url: str | None = None,
        timeout_seconds: float = 55.0,
        min_interval_seconds: float = 1.5,
        max_retries: int = 2,
        user_agent: str = "ZigZag-IDF/0.1 (Ile-de-France tourism assistant)",
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.overpass_url = overpass_url or settings.osm_overpass_url
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.user_agent = user_agent
        self._limiter = AsyncRateLimiter(min_interval_seconds)
        self._transport = transport

    async def _post_overpass(self, query: str) -> dict[str, Any]:
        """Execute an Overpass query with retries on transient 429/5xx errors."""
        urls = [self.overpass_url, *(u for u in OSM_OVERPASS_MIRRORS if u != self.overpass_url)]
        headers = {"User-Agent": self.user_agent}
        last_exc: Exception | None = None

        for attempt in range(self.max_retries + 1):
            url = urls[min(attempt, len(urls) - 1)]
            await self._limiter.wait()
            try:
                async with httpx.AsyncClient(
                    timeout=self.timeout_seconds, transport=self._transport
                ) as client:
                    response = await client.post(url, data={"data": query}, headers=headers)
                    if response.status_code in {429, 502, 503, 504}:
                        response.raise_for_status()
                    response.raise_for_status()
                    return response.json()
            except (httpx.HTTPError, ValueError) as exc:
                last_exc = exc
                logger.warning(
                    "Overpass request failed (attempt %d/%d, url=%s): %s",
                    attempt + 1,
                    self.max_retries + 1,
                    url,
                    exc,
                )
                if attempt < self.max_retries:
                    await asyncio.sleep(min(2.0 * (attempt + 1), 6.0))
        assert last_exc is not None
        raise last_exc

    async def fetch_department(
        self, department: str, *, include_dining: bool = True
    ) -> list[NormalizedPOI]:
        """Query Overpass API for POIs in one Île-de-France department."""
        queries = build_overpass_queries(department)
        if not include_dining:
            queries = queries[:1]

        now = datetime.now(UTC)
        seen: set[str] = set()
        results: list[NormalizedPOI] = []
        for idx, query in enumerate(queries):
            try:
                payload = await self._post_overpass(query)
            except (httpx.HTTPError, ValueError) as exc:
                if len(queries) == 1:
                    raise
                logger.warning(
                    "Overpass sub-query %d/%d failed for dept %s: %s",
                    idx + 1,
                    len(queries),
                    department,
                    exc,
                )
                continue
            for elem in payload.get("elements", []):
                parsed = parse_osm_element(elem, department_hint=department, acquired_at=now)
                if parsed is not None and parsed.id not in seen:
                    seen.add(parsed.id)
                    results.append(parsed)
        return results

    async def fetch_idf_pois(
        self,
        departments: tuple[str, ...] = IDF_DEPARTMENTS,
        *,
        include_dining: bool = True,
        fail_fast: bool = False,
    ) -> list[NormalizedPOI]:
        """Fetch and deduplicate OSM POIs across requested IDF departments."""
        seen: set[str] = set()
        results: list[NormalizedPOI] = []
        for dept in departments:
            try:
                dept_pois = await self.fetch_department(dept, include_dining=include_dining)
            except (httpx.HTTPError, ValueError) as exc:
                if fail_fast:
                    raise
                logger.warning("Skipping OSM department %s after error: %s", dept, exc)
                continue
            for poi in dept_pois:
                if poi.id not in seen:
                    seen.add(poi.id)
                    results.append(poi)
        return results


def load_osm_file(path: Path, department_hint: str | None = None) -> list[NormalizedPOI]:
    """Load POIs from a cached Overpass JSON file."""
    with path.open("r", encoding="utf-8") as fh:
        payload = json.load(fh)
    now = datetime.now(UTC)
    results: list[NormalizedPOI] = []
    for elem in payload.get("elements", []):
        parsed = parse_osm_element(elem, department_hint=department_hint, acquired_at=now)
        if parsed is not None:
            results.append(parsed)
    return results
