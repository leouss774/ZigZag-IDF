import pytest

from personalization.ranking import rank_pois
from shared.constants import Trait
from shared.schemas.poi import POI
from shared.schemas.profile import Profile, TraitEstimate


def poi(poi_id: str, *tags: str) -> POI:
    return POI(id=poi_id, name=poi_id, latitude=48.85, longitude=2.35, tags=list(tags))


def profile(**scores: float) -> Profile:
    return Profile(
        traits={Trait(name): TraitEstimate(score=s, confidence=1.0) for name, s in scores.items()}
    )


def ids(ranked: list) -> list[str]:
    return [item.poi_id for item in ranked]


def test_higher_affinity_ranks_first() -> None:
    ranked = rank_pois(
        [poi("museum", "art_or_architecture"), poi("park", "quiet")],
        profile(contemplation=0.9, aesthetic_sensitivity=0.2),
    )

    assert ids(ranked) == ["park", "museum"]
    assert ranked[0].affinity == pytest.approx((0.9 * 0.9 + 0.5) / (0.9 + 1.0))


def test_near_tie_is_broken_by_distance_not_a_real_gap() -> None:
    pois = [poi("far", "quiet"), poi("near", "scenic"), poi("far-better", "quiet")]
    user = profile(contemplation=0.81, aesthetic_sensitivity=0.80)
    distances = {"far": 5000.0, "near": 100.0, "far-better": 5000.0}

    assert ids(rank_pois(pois, user, distances))[0] == "near"

    clearly_better = profile(contemplation=0.95, aesthetic_sensitivity=0.5)
    assert ids(rank_pois(pois, clearly_better, distances))[:2] == ["far", "far-better"]


def test_pois_without_affinity_follow_in_discovery_order() -> None:
    pois = [poi("restaurant"), poi("unknown-tag", "rooftop"), poi("park", "quiet")]

    ranked = rank_pois(pois, profile(contemplation=0.1))

    assert ids(ranked) == ["park", "restaurant", "unknown-tag"]
    assert [item.affinity for item in ranked][1:] == [None, None]


def test_without_profile_keeps_order_and_invents_no_affinity() -> None:
    pois = [poi("b", "quiet"), poi("a", "scenic")]

    ranked = rank_pois(pois, None)

    assert ids(ranked) == ["b", "a"]
    assert all(item.affinity is None for item in ranked)


def test_unknown_traits_give_no_affinity() -> None:
    ranked = rank_pois([poi("park", "quiet")], profile(exploration=0.9))
    assert ranked[0].affinity is None


def test_priority_decreases_with_rank_and_stays_positive() -> None:
    ranked = rank_pois([poi(str(i)) for i in range(4)], None)

    assert [item.priority for item in ranked] == [1.0, 0.75, 0.5, 0.25]


def test_empty_input() -> None:
    assert rank_pois([], profile(comfort=0.5)) == []
