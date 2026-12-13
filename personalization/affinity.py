from collections.abc import Iterable

from shared.constants import Trait
from shared.poi_trait_mapping import POI_TAG_TRAIT_WEIGHTS
from shared.schemas.poi import POI
from shared.schemas.profile import Profile


def trait_relevance_for_tags(tags: Iterable[str]) -> dict[Trait, float]:
    """Return each trait's strongest approved mapping across the supplied POI tags."""
    relevance: dict[Trait, float] = {}
    for tag in tags:
        for trait, weight in POI_TAG_TRAIT_WEIGHTS.get(tag, {}).items():
            relevance[trait] = max(relevance.get(trait, 0.0), weight)
    return relevance


def calculate_affinity(profile: Profile, poi: POI) -> float | None:
    """Calculate structured profile-to-POI affinity, or None when evidence is unavailable."""
    relevance = trait_relevance_for_tags(poi.tags)
    weighted_scores: list[tuple[float, float]] = []

    for trait, trait_relevance in relevance.items():
        estimate = profile.traits.get(trait)
        if estimate is None:
            continue
        weight = trait_relevance * estimate.confidence
        if weight > 0:
            weighted_scores.append((estimate.score, weight))

    total_weight = sum(weight for _, weight in weighted_scores)
    if total_weight == 0:
        return None

    return sum(score * weight for score, weight in weighted_scores) / total_weight
