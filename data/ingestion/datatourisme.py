"""DATAtourisme REST v1 & JSON-LD ingestion pipeline for Île-de-France."""

from __future__ import annotations

import json
import logging
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from agents.tools.geo_utils import is_in_idf_bbox
from backend.app.config import settings
from data.ingestion.base import AsyncRateLimiter, extract_idf_department
from data.models import IDF_DEPARTMENTS, NormalizedPOI

logger = logging.getLogger(__name__)

DATATOURISME_LICENSE = "Licence Ouverte / Open Licence 2.0 (DATAtourisme)"


def _pick_localized_text(value: Any) -> str | None:
    """Extract French or English text from a DATAtourisme literal/localized field."""
    if value is None:
        return None
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or None
    if isinstance(value, dict):
        for key in ("@fr", "fr", "@en", "en", "@value"):
            candidate = value.get(key)
            if isinstance(candidate, str) and candidate.strip():
                return candidate.strip()
            if isinstance(candidate, list) and candidate:
                first = _pick_localized_text(candidate[0])
                if first:
                    return first
        for candidate in value.values():
            picked = _pick_localized_text(candidate)
            if picked:
                return picked
    if isinstance(value, list):
        for item in value:
            picked = _pick_localized_text(item)
            if picked:
                return picked
    return None


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _extract_location(item: dict[str, Any]) -> tuple[float, float, str | None, str | None, str | None] | None:
    """Extract (lat, lon, address, postal_code, city) from DATAtourisme isLocatedAt."""
    locations = _as_list(item.get("isLocatedAt"))
    for loc in locations:
        if not isinstance(loc, dict):
            continue
        geo = loc.get("schema:geo") or loc.get("geo") or {}
        if isinstance(geo, list):
            geo = geo[0] if geo else {}
        lat_raw = geo.get("schema:latitude") if isinstance(geo, dict) else None
        lon_raw = geo.get("schema:longitude") if isinstance(geo, dict) else None
        if lat_raw is None and isinstance(geo, dict):
            lat_raw = geo.get("latitude")
        if lon_raw is None and isinstance(geo, dict):
            lon_raw = geo.get("longitude")
        if lat_raw is None or lon_raw is None:
            continue
        try:
            lat = float(lat_raw)
            lon = float(lon_raw)
        except (TypeError, ValueError):
            continue

        addr_obj = loc.get("schema:address") or loc.get("address") or {}
        if isinstance(addr_obj, list):
            addr_obj = addr_obj[0] if addr_obj else {}
        if not isinstance(addr_obj, dict):
            addr_obj = {}

        street = _pick_localized_text(
            addr_obj.get("schema:streetAddress") or addr_obj.get("streetAddress")
        )
        postal_code = _pick_localized_text(
            addr_obj.get("schema:postalCode") or addr_obj.get("postalCode")
        )
        city_obj = addr_obj.get("hasAddressCity")
        city = _pick_localized_text(
            addr_obj.get("schema:addressLocality")
            or addr_obj.get("addressLocality")
            or (city_obj.get("label") if isinstance(city_obj, dict) else None)
        )
        if postal_code is None and isinstance(city_obj, dict):
            insee = city_obj.get("insee")
            if isinstance(insee, str) and len(insee) >= 2:
                postal_code = insee
        full_address = ", ".join(p for p in (street, postal_code, city) if p) or None
        return lat, lon, full_address, postal_code, city
    return None


def _extract_price(item: dict[str, Any]) -> float | None:
    """Extract minimum numeric price in EUR from DATAtourisme offers."""
    for offer in _as_list(item.get("offers")):
        if not isinstance(offer, dict):
            continue
        specs = _as_list(offer.get("schema:priceSpecification") or offer.get("priceSpecification"))
        for spec in specs:
            if not isinstance(spec, dict):
                continue
            for key in ("schema:minPrice", "minPrice", "schema:price", "price"):
                raw = spec.get(key)
                if raw is not None:
                    try:
                        return float(raw)
                    except (TypeError, ValueError):
                        continue
    return None


def _extract_opening_hours(item: dict[str, Any]) -> tuple[str | None, dict[str, Any]]:
    """Extract structured opening hours from isLocatedAt/schema:openingHoursSpecification."""
    windows: list[dict[str, Any]] = []
    for loc in _as_list(item.get("isLocatedAt")):
        if not isinstance(loc, dict):
            continue
        specs = _as_list(
            loc.get("schema:openingHoursSpecification") or loc.get("openingHoursSpecification")
        )
        for spec in specs:
            if not isinstance(spec, dict):
                continue
            opens = spec.get("schema:opens") or spec.get("opens")
            closes = spec.get("schema:closes") or spec.get("closes")
            valid_from = spec.get("schema:validFrom") or spec.get("validFrom")
            valid_through = spec.get("schema:validThrough") or spec.get("validThrough")
            days = spec.get("schema:dayOfWeek") or spec.get("dayOfWeek")
            if opens or closes:
                windows.append(
                    {
                        "opens": opens,
                        "closes": closes,
                        "valid_from": valid_from,
                        "valid_through": valid_through,
                        "days": _as_list(days),
                    }
                )
    if not windows:
        return None, {}
    first = windows[0]
    summary = (
        f"{first.get('opens', '?')}-{first.get('closes', '?')}"
        if first.get("opens") or first.get("closes")
        else None
    )
    return summary, {"windows": windows}


def parse_datatourisme_item(
    item: dict[str, Any],
    acquired_at: datetime | None = None,
) -> NormalizedPOI | None:
    """Parse a DATAtourisme REST v1 or JSON-LD object into a NormalizedPOI."""
    if not isinstance(item, dict):
        return None

    name = _pick_localized_text(item.get("rdfs:label") or item.get("label") or item.get("name"))
    if not name:
        return None

    location = _extract_location(item)
    if location is None:
        return None
    lat, lon, address, postal_code, city = location

    department = extract_idf_department(postal_code=postal_code)
    if department is None and not is_in_idf_bbox(lat, lon):
        return None

    raw_id = str(
        item.get("uuid")
        or item.get("dc:identifier")
        or item.get("@id")
        or item.get("uri")
        or item.get("id")
        or ""
    ).strip()
    if not raw_id:
        return None
    short_id = raw_id.rsplit("/", 1)[-1]
    canonical_id = f"dt:{short_id}"

    raw_types = [
        str(t).rsplit(":", 1)[-1]
        for t in _as_list(item.get("@type") or item.get("type"))
        if t
    ]
    description = None
    for desc in _as_list(item.get("hasDescription")):
        if isinstance(desc, dict):
            description = _pick_localized_text(
                desc.get("shortDescription")
                or desc.get("dc:description")
                or desc.get("description")
            )
            if description:
                break
    if description is None:
        description = _pick_localized_text(item.get("rdfs:comment"))

    opening_raw, opening_structured = _extract_opening_hours(item)
    price_eur = _extract_price(item)

    raw_tags: dict[str, Any] = {}
    if item.get("reducedMobilityAccess") is not None:
        raw_tags["wheelchair"] = "yes" if item["reducedMobilityAccess"] else "no"
    features = _as_list(item.get("hasFeature") or item.get("features"))
    feature_labels = [
        lbl
        for f in features
        if (lbl := _pick_localized_text(f.get("rdfs:label") if isinstance(f, dict) else f))
    ]
    if feature_labels:
        raw_tags["datatourisme_features"] = feature_labels

    verified_dt = acquired_at or datetime.now(UTC)
    last_update = item.get("lastUpdateDatatourisme")
    if isinstance(last_update, str):
        try:
            verified_dt = datetime.fromisoformat(last_update)
            if verified_dt.tzinfo is None:
                verified_dt = verified_dt.replace(tzinfo=UTC)
        except ValueError:
            pass

    return NormalizedPOI(
        id=canonical_id,
        name=name,
        latitude=lat,
        longitude=lon,
        source="datatourisme",
        source_id=raw_id,
        license=DATATOURISME_LICENSE,
        last_verified=verified_dt,
        raw_types=raw_types,
        raw_tags=raw_tags,
        tags=[t.lower() for t in raw_types],
        description=description,
        address=address,
        postal_code=postal_code,
        city=city,
        department=department,
        opening_hours_raw=opening_raw,
        opening_hours=opening_structured,
        price_eur=price_eur,
        sources_provenance={"datatourisme": raw_id},
    )


class DatatourismeClient:
    """Async REST client for https://api.datatourisme.fr/v1 with rate limiting."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout_seconds: float = 15.0,
        min_interval_seconds: float = 0.15,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.api_key = api_key if api_key is not None else settings.datatourisme_api_key
        self.base_url = (base_url or settings.datatourisme_base_url).rstrip("/")
        self.timeout_seconds = timeout_seconds
        self._limiter = AsyncRateLimiter(min_interval_seconds)
        self._transport = transport

    async def fetch_catalog_page(
        self,
        *,
        page: int = 1,
        page_size: int = 100,
        department: str | None = None,
        lang: str = "fr,en",
    ) -> dict[str, Any]:
        """Fetch one page from GET /v1/catalog using X-API-Key authentication."""
        if not self.api_key:
            raise ValueError("DATATOURISME_API_KEY is required to query api.datatourisme.fr.")

        await self._limiter.wait()
        params: dict[str, Any] = {
            "page": page,
            "page_size": page_size,
            "lang": lang,
        }
        if department:
            params["filters"] = (
                f"isLocatedAt.address.hasAddressCity.isPartOfDepartment.insee[in]={department}"
            )

        headers = {
            "X-API-Key": self.api_key,
            "Accept": "application/json",
        }
        async with httpx.AsyncClient(
            timeout=self.timeout_seconds, transport=self._transport
        ) as client:
            response = await client.get(
                f"{self.base_url}/catalog",
                params=params,
                headers=headers,
            )
            response.raise_for_status()
            return response.json()

    async def fetch_idf_pois(
        self,
        *,
        departments: tuple[str, ...] = IDF_DEPARTMENTS,
        page_size: int = 100,
        max_pages_per_department: int = 5,
    ) -> list[NormalizedPOI]:
        """Fetch and normalize POIs across Île-de-France departments."""
        results: list[NormalizedPOI] = []
        seen_ids: set[str] = set()
        now = datetime.now(UTC)

        for dept in departments:
            for page in range(1, max_pages_per_department + 1):
                payload = await self.fetch_catalog_page(
                    page=page,
                    page_size=page_size,
                    department=dept,
                )
                items = payload.get("objects") or payload.get("items") or payload.get("data") or []
                if not items:
                    break
                for item in items:
                    parsed = parse_datatourisme_item(item, acquired_at=now)
                    if parsed is not None and parsed.id not in seen_ids:
                        seen_ids.add(parsed.id)
                        results.append(parsed)
                if len(items) < page_size:
                    break
        return results


def load_datatourisme_file(path: Path) -> list[NormalizedPOI]:
    """Load and parse a local DATAtourisme JSON, JSON-LD, or ZIP export."""
    now = datetime.now(UTC)
    pois: list[NormalizedPOI] = []

    def _consume_json(data: Any) -> None:
        if isinstance(data, list):
            for entry in data:
                parsed = parse_datatourisme_item(entry, acquired_at=now)
                if parsed:
                    pois.append(parsed)
        elif isinstance(data, dict):
            graph = data.get("@graph") or data.get("objects") or data.get("items")
            if isinstance(graph, list):
                for entry in graph:
                    parsed = parse_datatourisme_item(entry, acquired_at=now)
                    if parsed:
                        pois.append(parsed)
            else:
                parsed = parse_datatourisme_item(data, acquired_at=now)
                if parsed:
                    pois.append(parsed)

    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path, "r") as zf:
            for name in zf.namelist():
                if name.endswith((".json", ".jsonld")):
                    with zf.open(name) as fh:
                        _consume_json(json.load(fh))
    else:
        with path.open("r", encoding="utf-8") as fh:
            _consume_json(json.load(fh))
    return pois
