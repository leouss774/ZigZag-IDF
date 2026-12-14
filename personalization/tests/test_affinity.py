import pytest

from personalization.affinity import calculate_affinity, trait_relevance_for_tags
from shared.constants import Trait
from shared.schemas.poi import POI
from shared.schemas.profile import Profile, TraitEstimate


def test_trait_relevance_uses_strongest_mapping_and_ignores_unknown_tags() -> None:
    relevance = trait_relevance_for_tags(["unusual", "less_touristy", "unknown"])

    assert relevance == {
        Trait.EXPLORATION: 0.8,
        Trait.NOVELTY_SEEKING: 0.9,
    }


def test_affinity_is_weighted_by_poi_relevance_and_profile_confidence() -> None:
    profile = Profile(
        traits={
            Trait.EXPLORATION: TraitEstimate(score=0.2, confidence=1.0),
            Trait.SOCIABILITY: TraitEstimate(score=0.8, confidence=0.5),
        }
    )
    poi = POI(
        id="poi-1",
        name="Atelier",
        latitude=48.85,
        longitude=2.35,
        tags=["less_touristy", "group_activity"],
    )

    affinity = calculate_affinity(profile, poi)

    expected = (0.2 * 0.8 + 0.8 * (0.9 * 0.5)) / (0.8 + 0.9 * 0.5)
    assert affinity == pytest.approx(expected)


@pytest.mark.parametrize(
    ("profile", "tags"),
    [
        (Profile(), ["quiet"]),
        (Profile(traits={Trait.EXPLORATION: TraitEstimate(score=0.7, confidence=0.0)}), ["less_touristy"]),
        (Profile(traits={Trait.EXPLORATION: TraitEstimate(score=0.7, confidence=1.0)}), ["unmapped"]),
    ],
)
def test_affinity_is_unavailable_without_known_weighted_evidence(
    profile: Profile,
    tags: list[str],
) -> None:
    poi = POI(
        id="poi-1",
        name="Lieu",
        latitude=48.85,
        longitude=2.35,
        tags=tags,
    )

    assert calculate_affinity(profile, poi) is None
