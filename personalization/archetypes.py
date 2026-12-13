"""Archetype definitions and assignment."""

from shared.constants import Archetype, Trait
from shared.schemas.profile import Profile, TraitEstimate

_ARCHETYPE_TRAITS: dict[Archetype, tuple[Trait, Trait]] = {
    Archetype.CURIOUS_EXPLORER: (Trait.EXPLORATION, Trait.NOVELTY_SEEKING),
    Archetype.CONTEMPLATIVE_AESTHETE: (
        Trait.AESTHETIC_SENSITIVITY,
        Trait.CONTEMPLATION,
    ),
    Archetype.RELAXED_WANDERER: (Trait.CONTEMPLATION, Trait.COMFORT),
    Archetype.SOCIAL_EXPLORER: (Trait.EXPLORATION, Trait.SOCIABILITY),
    Archetype.SOCIABLE_ADVENTURER: (Trait.NOVELTY_SEEKING, Trait.SOCIABILITY),
}

# Initial thresholds for synthetic-profile validation; revisit with user data.
_MIN_TRAIT_CONFIDENCE = 0.5
_MIN_TRAIT_SCORE = 0.5
_MIN_ARCHETYPE_SCORE = 0.65
_MIN_PRIMARY_MARGIN = 0.1
_MAX_SECONDARY_MARGIN = 0.15


def _eligible_archetype_score(
    traits: dict[Trait, TraitEstimate],
    archetype_traits: tuple[Trait, Trait],
) -> float | None:
    first, second = (traits.get(trait) for trait in archetype_traits)
    if first is None or second is None:
        return None
    if min(first.confidence, second.confidence) < _MIN_TRAIT_CONFIDENCE:
        return None
    if min(first.score, second.score) < _MIN_TRAIT_SCORE:
        return None

    score = (first.score + second.score) / 2
    if score < _MIN_ARCHETYPE_SCORE:
        return None
    return score


def assign_archetypes(
    profile: Profile,
) -> tuple[Archetype | None, Archetype | None]:
    """Return a primary and optional secondary archetype for a sufficiently clear profile."""
    ranked = [
        (archetype, score)
        for archetype, archetype_traits in _ARCHETYPE_TRAITS.items()
        if (score := _eligible_archetype_score(profile.traits, archetype_traits)) is not None
    ]
    ranked.sort(key=lambda item: (-item[1], item[0].value))

    if not ranked:
        return None, None

    primary, primary_score = ranked[0]
    if len(ranked) == 1:
        return primary, None

    second, second_score = ranked[1]
    margin = primary_score - second_score
    if margin < _MIN_PRIMARY_MARGIN:
        return None, None
    if margin <= _MAX_SECONDARY_MARGIN:
        return primary, second
    return primary, None
