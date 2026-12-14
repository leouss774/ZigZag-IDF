"""Deterministic 8-axis personality trait scoring for Île-de-France POIs."""

from __future__ import annotations

from data.models import TRAIT_AXES, NormalizedPOI

_CATEGORY_BASE_TRAITS: dict[str, dict[str, float]] = {
    "museum": {
        "cultural_curiosity": 0.90,
        "energy": 0.35,
        "sociability": 0.35,
        "adventure": 0.40,
        "gastronomy": 0.15,
        "comfort_budget": 0.55,
        "nature_urban": 0.85,
        "authenticity": 0.50,
    },
    "monument": {
        "cultural_curiosity": 0.85,
        "energy": 0.45,
        "sociability": 0.40,
        "adventure": 0.35,
        "gastronomy": 0.15,
        "comfort_budget": 0.50,
        "nature_urban": 0.70,
        "authenticity": 0.45,
    },
    "park_garden": {
        "cultural_curiosity": 0.35,
        "energy": 0.55,
        "sociability": 0.45,
        "adventure": 0.45,
        "gastronomy": 0.20,
        "comfort_budget": 0.20,
        "nature_urban": 0.10,
        "authenticity": 0.65,
    },
    "restaurant": {
        "cultural_curiosity": 0.30,
        "energy": 0.30,
        "sociability": 0.70,
        "adventure": 0.45,
        "gastronomy": 0.90,
        "comfort_budget": 0.55,
        "nature_urban": 0.85,
        "authenticity": 0.65,
    },
    "cafe_bakery": {
        "cultural_curiosity": 0.25,
        "energy": 0.20,
        "sociability": 0.60,
        "adventure": 0.35,
        "gastronomy": 0.80,
        "comfort_budget": 0.35,
        "nature_urban": 0.85,
        "authenticity": 0.75,
    },
    "bar_nightlife": {
        "cultural_curiosity": 0.20,
        "energy": 0.75,
        "sociability": 0.95,
        "adventure": 0.65,
        "gastronomy": 0.55,
        "comfort_budget": 0.50,
        "nature_urban": 0.95,
        "authenticity": 0.70,
    },
    "market_shopping": {
        "cultural_curiosity": 0.45,
        "energy": 0.55,
        "sociability": 0.70,
        "adventure": 0.60,
        "gastronomy": 0.75,
        "comfort_budget": 0.40,
        "nature_urban": 0.80,
        "authenticity": 0.85,
    },
    "viewpoint": {
        "cultural_curiosity": 0.45,
        "energy": 0.55,
        "sociability": 0.40,
        "adventure": 0.60,
        "gastronomy": 0.10,
        "comfort_budget": 0.20,
        "nature_urban": 0.45,
        "authenticity": 0.55,
    },
    "activity": {
        "cultural_curiosity": 0.55,
        "energy": 0.70,
        "sociability": 0.60,
        "adventure": 0.75,
        "gastronomy": 0.25,
        "comfort_budget": 0.55,
        "nature_urban": 0.60,
        "authenticity": 0.60,
    },
    "event_venue": {
        "cultural_curiosity": 0.70,
        "energy": 0.60,
        "sociability": 0.80,
        "adventure": 0.60,
        "gastronomy": 0.30,
        "comfort_budget": 0.60,
        "nature_urban": 0.90,
        "authenticity": 0.65,
    },
}


def _clamp(value: float) -> float:
    return round(max(0.0, min(1.0, value)), 3)


def compute_trait_vector(
    poi: NormalizedPOI,
    *,
    category: str,
    price_tier: int | None = None,
) -> dict[str, float]:
    """Compute a normalized [0.0, 1.0] trait vector across the 8 personality axes."""
    base = dict(_CATEGORY_BASE_TRAITS.get(category, _CATEGORY_BASE_TRAITS["activity"]))

    if price_tier is not None:
        base["comfort_budget"] = min(1.0, price_tier * 0.24)
    if poi.department and poi.department != "75":
        # Outer IDF destinations skew slightly higher on exploration & local authenticity
        base["adventure"] = base["adventure"] + 0.12
        base["authenticity"] = base["authenticity"] + 0.10
        base["nature_urban"] = base["nature_urban"] - 0.10

    if poi.indoor is False:
        base["nature_urban"] = base["nature_urban"] - 0.15
        base["energy"] = base["energy"] + 0.08

    return {axis: _clamp(base.get(axis, 0.5)) for axis in TRAIT_AXES}
