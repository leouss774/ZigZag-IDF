import pytest

from agents.nodes.ranking import ranking_node
from shared.constants import Trait
from shared.schemas.profile import Profile, TraitEstimate


def raw_poi(poi_id: str, latitude: float, *tags: str) -> dict:
    return {
        "id": poi_id,
        "name": poi_id,
        "latitude": latitude,
        "longitude": 2.35,
        "tags": list(tags),
        "category": "museum",
    }


def test_ranking_node_reorders_pois_and_keeps_their_fields() -> None:
    profile = Profile(traits={Trait.CONTEMPLATION: TraitEstimate(score=0.8, confidence=1.0)})
    pois = [raw_poi("bar", 48.86), raw_poi("garden", 48.85, "quiet")]

    result = ranking_node({"profile": profile.model_dump(mode="json"), "pois": pois})

    assert [p["id"] for p in result["pois"]] == ["garden", "bar"]
    assert result["pois"][0]["category"] == "museum"
    assert result["affinity_by_id"] == {
        "garden": pytest.approx((0.8 * 0.9 + 0.5) / 1.9),
        "bar": None,
    }
    assert result["scores_by_id"] == {"garden": 1.0, "bar": 0.5}


def test_ranking_node_uses_trip_start_for_near_ties() -> None:
    pois = [raw_poi("far", 48.95, "quiet"), raw_poi("near", 48.851, "quiet")]
    state = {
        "profile": Profile(
            traits={Trait.CONTEMPLATION: TraitEstimate(score=0.7, confidence=1.0)}
        ).model_dump(mode="json"),
        "pois": pois,
        "trip_config": {"start_latitude": 48.85, "start_longitude": 2.35},
    }

    assert [p["id"] for p in ranking_node(state)["pois"]] == ["near", "far"]


def test_ranking_node_without_profile_keeps_discovery_order() -> None:
    pois = [raw_poi("b", 48.86, "quiet"), raw_poi("a", 48.85, "scenic")]

    result = ranking_node({"pois": pois})

    assert [p["id"] for p in result["pois"]] == ["b", "a"]
    assert set(result["affinity_by_id"].values()) == {None}


def test_ranking_node_is_a_no_op_without_pois() -> None:
    assert ranking_node({}) == {}
