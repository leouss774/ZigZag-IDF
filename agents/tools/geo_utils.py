"""Utilitaires géographiques pour l'Île-de-France."""

from __future__ import annotations

import math

EARTH_RADIUS_M = 6_371_000.0
IDF_MIN_LAT = 48.10
IDF_MAX_LAT = 49.26
IDF_MIN_LON = 1.44
IDF_MAX_LON = 3.56


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in meters between two WGS84 coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return EARTH_RADIUS_M * c


def is_in_idf_bbox(latitude: float, longitude: float) -> bool:
    """Return True if coordinates fall inside the Île-de-France bounding box."""
    return IDF_MIN_LAT <= latitude <= IDF_MAX_LAT and IDF_MIN_LON <= longitude <= IDF_MAX_LON


def estimate_walk_minutes(distance_meters: float, speed_kmh: float = 4.5) -> int:
    """Estimate walking time in minutes with a urban detour factor of 1.25."""
    if distance_meters <= 0:
        return 0
    adjusted_m = distance_meters * 1.25
    meters_per_min = (speed_kmh * 1000.0) / 60.0
    return max(1, math.ceil(adjusted_m / meters_per_min))
