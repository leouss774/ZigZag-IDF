"""Domain models and constants for Dev B data ingestion and enrichment."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from shared.schemas.poi import POI as SharedPOI

IDF_DEPARTMENTS: tuple[str, ...] = ("75", "77", "78", "91", "92", "93", "94", "95")

# Bounding box covering Paris and all 7 outer IDF departments (77, 78, 91, 92, 93, 94, 95)
IDF_BBOX: tuple[float, float, float, float] = (48.10, 1.44, 49.26, 3.56)

TRAIT_AXES: tuple[str, ...] = (
    "cultural_curiosity",
    "energy",
    "sociability",
    "adventure",
    "gastronomy",
    "comfort_budget",
    "nature_urban",
    "authenticity",
)

POI_CATEGORIES: tuple[str, ...] = (
    "museum",
    "monument",
    "park_garden",
    "restaurant",
    "cafe_bakery",
    "bar_nightlife",
    "market_shopping",
    "viewpoint",
    "activity",
    "event_venue",
)

DIETARY_KEYS: tuple[str, ...] = (
    "halal",
    "kosher",
    "vegetarian",
    "vegan",
    "no_pork",
    "no_alcohol",
    "gluten_free",
    "lactose_free",
)

DietaryStatus = Literal["verified", "false", "unknown"]


class NormalizedPOI(BaseModel):
    """Intermediate POI normalized from DATAtourisme, OSM, or local seeds."""

    id: str
    name: str
    latitude: float
    longitude: float
    source: str
    source_id: str
    license: str | None = None
    last_verified: datetime = Field(default_factory=lambda: datetime.now(UTC))

    raw_types: list[str] = Field(default_factory=list)
    raw_tags: dict[str, Any] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)
    description: str | None = None
    image_url: str | None = None

    address: str | None = None
    postal_code: str | None = None
    city: str | None = None
    department: str | None = None

    opening_hours_raw: str | None = None
    opening_hours: dict[str, Any] = Field(default_factory=dict)
    price_eur: float | None = None
    price_tier: int | None = None
    indoor: bool | None = None
    sources_provenance: dict[str, Any] = Field(default_factory=dict)


class EnrichedPOI(BaseModel):
    """Fully enriched POI ready for PostGIS storage, caching, and planning."""

    id: str
    name: str
    category: str
    subcategory: str | None = None
    description: str | None = None
    image_url: str | None = None

    latitude: float
    longitude: float
    address: str | None = None
    postal_code: str | None = None
    city: str | None = None
    department: str | None = None

    opening_hours_raw: str | None = None
    opening_hours: dict[str, Any] = Field(default_factory=dict)
    typical_duration_min: int = 60
    price_eur: float | None = None
    price_tier: int | None = None
    indoor: bool | None = None

    tags: list[str] = Field(default_factory=list)
    dietary_tags: dict[str, DietaryStatus] = Field(default_factory=dict)
    accessibility: dict[str, bool | None] = Field(default_factory=dict)
    traits: dict[str, float] = Field(default_factory=dict)
    embedding: list[float] | None = None

    source: str
    source_id: str
    sources_provenance: dict[str, Any] = Field(default_factory=dict)
    license: str | None = None
    last_verified: datetime = Field(default_factory=lambda: datetime.now(UTC))

    def to_shared_poi(self) -> SharedPOI:
        """Convert to the current shared.schemas.poi.POI contract."""
        return SharedPOI(
            id=self.id,
            name=self.name,
            latitude=self.latitude,
            longitude=self.longitude,
            category=self.category,
            city=self.city,
            image_url=self.image_url,
            tags=list(dict.fromkeys([self.category, *self.tags])),
        )
