"""POI ranking agent: orders discovered POIs by profile affinity, without an LLM."""

from typing import Any

from agents.tools.geo_utils import haversine_meters
from personalization.ranking import rank_pois
from shared.schemas.poi import POI
from shared.schemas.profile import Profile
from shared.state import TripState


def ranking_node(state: TripState) -> dict[str, Any]:
    """Reorder ``pois`` and expose per-POI affinity and optimizer priority.

    Reads the profile but never modifies it. Hard constraints are expected to have been
    applied by discovery already.
    """
    raw_pois = state.get("pois") or []
    if not raw_pois:
        return {}

    raw_profile = state.get("profile")
    profile = Profile.model_validate(raw_profile) if raw_profile else None
    pois = [POI.model_validate(raw) for raw in raw_pois]

    trip = state.get("trip_config") or {}
    start = (trip.get("start_latitude"), trip.get("start_longitude"))
    distance_m = (
        {poi.id: haversine_meters(start[0], start[1], poi.latitude, poi.longitude) for poi in pois}
        if None not in start
        else None
    )

    ranked = rank_pois(pois, profile, distance_m)
    raw_by_id = {str(raw["id"]): raw for raw in raw_pois}
    return {
        "pois": [raw_by_id[item.poi_id] for item in ranked],
        "affinity_by_id": {item.poi_id: item.affinity for item in ranked},
        "scores_by_id": {item.poi_id: item.priority for item in ranked},
    }
