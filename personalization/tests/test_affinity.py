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

    # Prior: pseudo-weight 1.0 on the neutral score 0.5.
    expected = (0.2 * 0.8 + 0.8 * (0.9 * 0.5) + 0.5) / (0.8 + 0.9 * 0.5 + 1.0)
    assert affinity == pytest.approx(expected)


@pytest.mark.parametrize(
    ("profile", "tags"),
    [
        (Profile(), ["quiet"]),
        (
            Profile(traits={Trait.EXPLORATION: TraitEstimate(score=0.7, confidence=0.0)}),
            ["less_touristy"],
        ),
        (
            Profile(traits={Trait.EXPLORATION: TraitEstimate(score=0.7, confidence=1.0)}),
            ["unmapped"],
        ),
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


def test_single_matching_tag_no_longer_reaches_an_extreme_affinity() -> None:
    profile = Profile(traits={Trait.COMFORT: TraitEstimate(score=1.0, confidence=1.0)})
    poi = POI(id="poi-1", name="Lieu", latitude=48.85, longitude=2.35, tags=["easy_access"])

    assert calculate_affinity(profile, poi) == pytest.approx((0.9 + 0.5) / 1.9)


def test_more_evidence_pulls_affinity_further_from_neutral() -> None:
    profile = Profile(
        traits={
            Trait.CONTEMPLATION: TraitEstimate(score=0.9, confidence=1.0),
            Trait.AESTHETIC_SENSITIVITY: TraitEstimate(score=0.9, confidence=1.0),
        }
    )

    def affinity(*tags: str) -> float:
        poi = POI(id="p", name="p", latitude=48.85, longitude=2.35, tags=list(tags))
        return calculate_affinity(profile, poi)

    assert 0.5 < affinity("quiet") < affinity("quiet", "scenic") < 0.9
