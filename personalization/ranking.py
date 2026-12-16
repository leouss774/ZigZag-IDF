"""Deterministic ranking of eligible POIs for a profile."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import floor, inf

from personalization.affinity import calculate_affinity
from shared.schemas.poi import POI
from shared.schemas.profile import Profile

# Affinities this close count as a near-tie, which travel distance then breaks.
# Sized for the shrunk affinity scale, where differences are roughly halved.
AFFINITY_TIE_TOLERANCE = 0.02


@dataclass(frozen=True)
class RankedPOI:
    poi_id: str
    # None when no known profile trait maps to the POI; never a made-up value.
    affinity: float | None
    # Rank-derived weight in (0, 1] for the optimizer; not an affinity.
    priority: float


def rank_pois(
    pois: Sequence[POI],
    profile: Profile | None,
    distance_m: Mapping[str, float] | None = None,
) -> list[RankedPOI]:
    """Rank POIs already filtered by hard constraints, best first.

    POIs with a personalized affinity come first, by affinity, with near-ties broken by
    distance. POIs without one follow in their input order, which carries trip relevance
    from discovery (semantic or distance order).
    """
    distances = distance_m or {}
    affinities = {
        poi.id: calculate_affinity(profile, poi) if profile is not None else None for poi in pois
    }

    personalized = [poi for poi in pois if affinities[poi.id] is not None]
    generic = [poi for poi in pois if affinities[poi.id] is None]
    personalized.sort(
        key=lambda poi: (
            -floor(affinities[poi.id] / AFFINITY_TIE_TOLERANCE + 1e-9),
            distances.get(poi.id, inf),
        )
    )

    ordered = personalized + generic
    count = len(ordered)
    return [
        RankedPOI(poi_id=poi.id, affinity=affinities[poi.id], priority=1 - index / count)
        for index, poi in enumerate(ordered)
    ]
