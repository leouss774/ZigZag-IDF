"""Canonical POI category, indoor/outdoor, duration, and price tier mapping."""

from __future__ import annotations

from data.models import NormalizedPOI

DEFAULT_DURATION_BY_CATEGORY: dict[str, int] = {
    "museum": 120,
    "monument": 60,
    "park_garden": 75,
    "restaurant": 75,
    "cafe_bakery": 40,
    "bar_nightlife": 90,
    "market_shopping": 60,
    "viewpoint": 25,
    "activity": 90,
    "event_venue": 120,
}

DEFAULT_INDOOR_BY_CATEGORY: dict[str, bool | None] = {
    "museum": True,
    "monument": None,
    "park_garden": False,
    "restaurant": True,
    "cafe_bakery": True,
    "bar_nightlife": True,
    "market_shopping": None,
    "viewpoint": False,
    "activity": None,
    "event_venue": True,
}


def classify_poi(poi: NormalizedPOI) -> tuple[str, str | None, bool | None, int, int | None]:
    """Infer (category, subcategory, indoor, typical_duration_min, price_tier)."""
    tags = poi.raw_tags
    raw_types_lower = " ".join(poi.raw_types).lower()

    amenity = str(tags.get("amenity", "")).lower()
    tourism = str(tags.get("tourism", "")).lower()
    historic = str(tags.get("historic", "")).lower()
    leisure = str(tags.get("leisure", "")).lower()

    category = "activity"
    subcategory: str | None = None

    if tourism == "museum" or "museum" in raw_types_lower:
        category = "museum"
        subcategory = str(tags.get("museum") or "museum")
    elif historic in {"monument", "castle", "memorial", "archaeological_site", "ruins"} or any(
        k in raw_types_lower for k in ("castle", "monument", "culturalsite", "church", "abbey")
    ):
        category = "monument"
        subcategory = historic or "heritage"
    elif leisure in {"park", "garden", "nature_reserve"} or any(
        k in raw_types_lower for k in ("park", "garden", "parkandgarden")
    ):
        category = "park_garden"
        subcategory = leisure or "park"
    elif amenity in {"restaurant", "fast_food"} or "restaurant" in raw_types_lower:
        category = "restaurant"
        subcategory = str(tags.get("cuisine") or amenity or "restaurant")
    elif amenity in {"cafe", "ice_cream"} or any(
        k in raw_types_lower for k in ("cafe", "teahouse", "bakery")
    ):
        category = "cafe_bakery"
        subcategory = str(tags.get("cuisine") or amenity or "cafe")
    elif amenity in {"bar", "pub", "nightclub", "biergarten"} or "bar" in raw_types_lower:
        category = "bar_nightlife"
        subcategory = amenity or "bar"
    elif amenity == "marketplace" or any(
        k in raw_types_lower for k in ("market", "boutiqueorlocalshop", "store", "shop")
    ):
        category = "market_shopping"
        subcategory = "market" if amenity == "marketplace" else "shop"
    elif tourism == "viewpoint" or "viewpoint" in raw_types_lower:
        category = "viewpoint"
        subcategory = "viewpoint"
    elif amenity in {"theatre", "cinema", "arts_centre"} or "event" in raw_types_lower:
        category = "event_venue"
        subcategory = amenity or "venue"
    elif tourism in {"attraction", "theme_park", "gallery", "artwork"}:
        category = "museum" if tourism == "gallery" else "activity"
        subcategory = tourism

    indoor = poi.indoor if poi.indoor is not None else DEFAULT_INDOOR_BY_CATEGORY.get(category)
    duration = DEFAULT_DURATION_BY_CATEGORY.get(category, 60)

    price_tier = poi.price_tier
    if price_tier is None and poi.price_eur is not None:
        if poi.price_eur <= 0:
            price_tier = 0
        elif poi.price_eur < 15:
            price_tier = 1
        elif poi.price_eur < 35:
            price_tier = 2
        elif poi.price_eur < 70:
            price_tier = 3
        else:
            price_tier = 4

    return category, subcategory, indoor, duration, price_tier
