"""PostGIS repository for storing and querying POIs with Redis caching."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.core.cache import RedisCache, build_cache_key, hash_params
from backend.app.db.models.poi import POIRecord
from data.enrichment.embeddings import compute_text_embedding
from data.models import EnrichedPOI


def _record_to_dict(row: POIRecord) -> dict[str, Any]:
    """Serialize a POIRecord ORM instance to a JSON-friendly dictionary."""
    return {
        "id": row.id,
        "name": row.name,
        "category": row.category,
        "subcategory": row.subcategory,
        "description": row.description,
        "image_url": row.image_url,
        "latitude": row.latitude,
        "longitude": row.longitude,
        "address": row.address,
        "postal_code": row.postal_code,
        "city": row.city,
        "department": row.department,
        "opening_hours_raw": row.opening_hours_raw,
        "opening_hours": row.opening_hours,
        "typical_duration_min": row.typical_duration_min,
        "price_eur": row.price_eur,
        "price_tier": row.price_tier,
        "indoor": row.indoor,
        "tags": row.tags,
        "dietary_tags": row.dietary_tags,
        "accessibility": row.accessibility,
        "traits": row.traits,
        "source": row.source,
        "source_id": row.source_id,
        "sources_provenance": row.sources_provenance,
        "license": row.license,
        "last_verified": row.last_verified.isoformat(),
    }


def _clip(value: str | None, column: str) -> str | None:
    """Cut free-text source values (e.g. OSM tags) to the column's length."""
    return value[: POIRecord.__table__.c[column].type.length] if value else value


def upsert_pois(session: Session, pois: Sequence[EnrichedPOI], batch_size: int = 250) -> int:
    """Idempotently upsert enriched POIs into PostgreSQL/PostGIS."""
    if not pois:
        return 0

    total = 0
    now = datetime.now(UTC)
    for start in range(0, len(pois), batch_size):
        chunk = pois[start : start + batch_size]
        rows = [
            {
                "id": poi.id,
                "name": _clip(poi.name, "name"),
                "category": poi.category,
                "subcategory": _clip(poi.subcategory, "subcategory"),
                "description": poi.description,
                "image_url": poi.image_url,
                "latitude": poi.latitude,
                "longitude": poi.longitude,
                "geom": func.ST_SetSRID(func.ST_MakePoint(poi.longitude, poi.latitude), 4326),
                "address": _clip(poi.address, "address"),
                "postal_code": _clip(poi.postal_code, "postal_code"),
                "city": _clip(poi.city, "city"),
                "department": poi.department,
                "opening_hours_raw": _clip(poi.opening_hours_raw, "opening_hours_raw"),
                "opening_hours": poi.opening_hours,
                "typical_duration_min": poi.typical_duration_min,
                "price_eur": poi.price_eur,
                "price_tier": poi.price_tier,
                "indoor": poi.indoor,
                "tags": poi.tags,
                "dietary_tags": poi.dietary_tags,
                "accessibility": poi.accessibility,
                "traits": poi.traits,
                "embedding": poi.embedding,
                "source": poi.source,
                "source_id": poi.source_id,
                "sources_provenance": poi.sources_provenance,
                "license": _clip(poi.license, "license"),
                "last_verified": poi.last_verified,
                "created_at": now,
                "updated_at": now,
            }
            for poi in chunk
        ]
        stmt = pg_insert(POIRecord).values(rows)
        excluded = stmt.excluded
        upsert_stmt = stmt.on_conflict_do_update(
            constraint="uq_pois_source_source_id",
            set_={
                "name": excluded.name,
                "category": excluded.category,
                "subcategory": excluded.subcategory,
                "description": excluded.description,
                # A failed photo lookup must not erase a photo already stored.
                "image_url": func.coalesce(excluded.image_url, POIRecord.image_url),
                "latitude": excluded.latitude,
                "longitude": excluded.longitude,
                "geom": excluded.geom,
                "address": excluded.address,
                "postal_code": excluded.postal_code,
                "city": excluded.city,
                "department": excluded.department,
                "opening_hours_raw": excluded.opening_hours_raw,
                "opening_hours": excluded.opening_hours,
                "typical_duration_min": excluded.typical_duration_min,
                "price_eur": excluded.price_eur,
                "price_tier": excluded.price_tier,
                "indoor": excluded.indoor,
                "tags": excluded.tags,
                "dietary_tags": excluded.dietary_tags,
                "accessibility": excluded.accessibility,
                "traits": excluded.traits,
                "embedding": excluded.embedding,
                "sources_provenance": excluded.sources_provenance,
                "license": excluded.license,
                "last_verified": excluded.last_verified,
                "updated_at": now,
            },
        )
        session.execute(upsert_stmt)
        total += len(chunk)
    session.commit()
    return total


def get_poi_by_id(
    session: Session,
    poi_id: str,
    cache: RedisCache | None = None,
) -> dict[str, Any] | None:
    """Fetch a single POI by primary ID, checking Redis cache first."""
    cache_key = build_cache_key("poi", "detail", poi_id)
    if cache is not None:
        cached = cache.get_json(cache_key)
        if cached is not None:
            return cached

    row = session.get(POIRecord, poi_id)
    if row is None:
        return None
    data = _record_to_dict(row)
    if cache is not None:
        cache.set_json(cache_key, data, settings.cache_ttl_poi_detail_seconds)
    return data


def search_pois(
    session: Session,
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
    cache: RedisCache | None = None,
) -> list[dict[str, Any]]:
    """Query POIs using PostGIS spatial distance and strict dietary/PMR filters."""
    filter_params = {
        "lat": round(latitude, 4) if latitude is not None else None,
        "lon": round(longitude, 4) if longitude is not None else None,
        "radius_m": round(radius_m, 1),
        "categories": sorted(categories) if categories else [],
        "departments": sorted(departments) if departments else [],
        "dietary": sorted(dietary_constraints) if dietary_constraints else [],
        "pmr": require_pmr,
        "indoor": indoor_only,
        "limit": limit,
        "prefer_images": prefer_images,
    }
    cache_key = build_cache_key("poi", "query", hash_params(filter_params))
    if cache is not None:
        cached = cache.get_json(cache_key)
        if isinstance(cached, list):
            return cached

    stmt = select(POIRecord)
    if prefer_images:
        # Places with a photo come first; distance orders each group.
        stmt = stmt.order_by(POIRecord.image_url.is_(None))
    if categories:
        stmt = stmt.where(POIRecord.category.in_(list(categories)))
    if departments:
        stmt = stmt.where(POIRecord.department.in_(list(departments)))
    if indoor_only:
        stmt = stmt.where(POIRecord.indoor.is_(True))
    if require_pmr:
        stmt = stmt.where(POIRecord.accessibility["pmr"].astext == "true")
    if dietary_constraints:
        for constraint in dietary_constraints:
            stmt = stmt.where(POIRecord.dietary_tags[constraint].astext == "verified")

    if latitude is not None and longitude is not None:
        point_geog = text(
            "ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography"
        ).bindparams(lon=longitude, lat=latitude)
        poi_geog = text("pois.geom::geography")
        stmt = stmt.where(func.ST_DWithin(poi_geog, point_geog, radius_m)).order_by(
            func.ST_Distance(poi_geog, point_geog)
        )
    else:
        stmt = stmt.order_by(POIRecord.name)

    rows = session.scalars(stmt.limit(limit)).all()
    results = [_record_to_dict(row) for row in rows]
    if cache is not None:
        cache.set_json(cache_key, results, settings.cache_ttl_poi_query_seconds)
    return results


def search_pois_semantic(
    session: Session,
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
    cache: RedisCache | None = None,
) -> list[dict[str, Any]]:
    """Rank POIs by pgvector cosine similarity under spatial and hard constraint filters."""
    query_vec = compute_text_embedding(query_text)
    filter_params = {
        "q": query_text.strip().lower(),
        "lat": round(latitude, 4) if latitude is not None else None,
        "lon": round(longitude, 4) if longitude is not None else None,
        "radius_m": round(radius_m, 1),
        "categories": sorted(categories) if categories else [],
        "dietary": sorted(dietary_constraints) if dietary_constraints else [],
        "pmr": require_pmr,
        "indoor": indoor_only,
        "limit": limit,
    }
    cache_key = build_cache_key("poi", "semantic", hash_params(filter_params))
    if cache is not None:
        cached = cache.get_json(cache_key)
        if isinstance(cached, list):
            return cached

    stmt = select(POIRecord).where(POIRecord.embedding.is_not(None))
    if categories:
        stmt = stmt.where(POIRecord.category.in_(list(categories)))
    if indoor_only:
        stmt = stmt.where(POIRecord.indoor.is_(True))
    if require_pmr:
        stmt = stmt.where(POIRecord.accessibility["pmr"].astext == "true")
    if dietary_constraints:
        for constraint in dietary_constraints:
            stmt = stmt.where(POIRecord.dietary_tags[constraint].astext == "verified")
    if latitude is not None and longitude is not None:
        point_geog = text(
            "ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography"
        ).bindparams(lon=longitude, lat=latitude)
        stmt = stmt.where(func.ST_DWithin(text("pois.geom::geography"), point_geog, radius_m))

    stmt = stmt.order_by(POIRecord.embedding.cosine_distance(query_vec)).limit(limit)
    rows = session.scalars(stmt).all()
    results = [_record_to_dict(row) for row in rows]
    if cache is not None:
        cache.set_json(cache_key, results, settings.cache_ttl_poi_query_seconds)
    return results
