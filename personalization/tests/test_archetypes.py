import pytest

from personalization.archetypes import assign_archetypes
from shared.constants import Archetype, Trait
from shared.schemas.profile import Profile, TraitEstimate


def make_profile(
    *,
    exploration: float | None = None,
    sociability: float | None = None,
    contemplation: float | None = None,
    aesthetic_sensitivity: float | None = None,
    novelty_seeking: float | None = None,
    comfort: float | None = None,
    confidence: float = 1.0,
) -> Profile:
    scores = {
        Trait.EXPLORATION: exploration,
        Trait.SOCIABILITY: sociability,
        Trait.CONTEMPLATION: contemplation,
        Trait.AESTHETIC_SENSITIVITY: aesthetic_sensitivity,
        Trait.NOVELTY_SEEKING: novelty_seeking,
        Trait.COMFORT: comfort,
    }
    return Profile(
        traits={
            trait: TraitEstimate(score=score, confidence=confidence)
            for trait, score in scores.items()
            if score is not None
        }
    )


def test_incomplete_profile_does_not_receive_an_archetype() -> None:
    profile = make_profile(exploration=0.9)

    assert assign_archetypes(profile) == (None, None)


def test_neutral_profile_does_not_receive_an_archetype() -> None:
    profile = make_profile(
        exploration=0.5,
        sociability=0.5,
        contemplation=0.5,
        aesthetic_sensitivity=0.5,
        novelty_seeking=0.5,
        comfort=0.5,
    )

    assert assign_archetypes(profile) == (None, None)


def test_clear_dominant_pair_receives_a_primary_archetype() -> None:
    profile = make_profile(exploration=0.9, novelty_seeking=0.8)

    assert assign_archetypes(profile) == (Archetype.CURIOUS_EXPLORER, None)


def test_low_confidence_traits_do_not_receive_an_archetype() -> None:
    profile = make_profile(
        exploration=0.9,
        novelty_seeking=0.8,
        confidence=0.49,
    )

    assert assign_archetypes(profile) == (None, None)


def test_tied_archetypes_are_treated_as_ambiguous() -> None:
    profile = make_profile(
        exploration=0.9,
        novelty_seeking=0.8,
        sociability=0.8,
    )

    assert assign_archetypes(profile) == (None, None)


def test_close_but_distinct_candidate_can_be_secondary() -> None:
    profile = make_profile(
        exploration=0.9,
        novelty_seeking=0.8,
        sociability=0.56,
    )

    assert assign_archetypes(profile) == (
        Archetype.CURIOUS_EXPLORER,
        Archetype.SOCIAL_EXPLORER,
    )


@pytest.mark.parametrize(
    ("exploration", "novelty_seeking"),
    [(0.49, 0.9), (0.9, 0.49), (0.64, 0.64)],
)
def test_archetype_requires_both_traits_to_be_marked(
    exploration: float,
    novelty_seeking: float,
) -> None:
    profile = make_profile(
        exploration=exploration,
        novelty_seeking=novelty_seeking,
    )

    assert assign_archetypes(profile) == (None, None)
