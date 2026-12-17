import pytest

from agents.graph.subgraphs.discovery_swipe import build_discovery_swipe_subgraph
from shared.constants import Trait
from shared.schemas.profile import Profile, TraitEstimate


def test_discovery_swipe_subgraph_proposes_and_applies_profile_updates() -> None:
    profile = Profile(
        traits={
            Trait.EXPLORATION: TraitEstimate(score=0.5, confidence=1.0),
        }
    )
    initial_state = {
        "profile": profile.model_dump(mode="json"),
        "questionnaire_baseline": {
            "exploration": {"score": 0.5, "confidence": 1.0},
        },
        "active_swipe_feedback": {
            "poi-1": {
                "direction": "positive",
                "poi_tags": ["less_touristy"],
            },
        },
    }

    result = build_discovery_swipe_subgraph(base_step=0.1).invoke(initial_state)
    updated_profile = Profile.model_validate(result["profile"])

    assert updated_profile.traits[Trait.EXPLORATION].score == pytest.approx(0.58)
    assert result["profile_updates"] == {}


def test_discovery_swipe_subgraph_is_a_no_op_without_feedback() -> None:
    profile = Profile()
    initial_state = {"profile": profile.model_dump(mode="json")}

    result = build_discovery_swipe_subgraph(base_step=0.1).invoke(initial_state)

    assert result["profile"] == initial_state["profile"]


def _raw_poi(poi_id: str, *tags: str) -> dict:
    return {"id": poi_id, "name": poi_id, "latitude": 48.85, "longitude": 2.35, "tags": list(tags)}


def test_next_deck_is_ranked_with_the_profile_updated_by_the_latest_swipe() -> None:
    profile = Profile(
        traits={
            Trait.CONTEMPLATION: TraitEstimate(score=0.5, confidence=1.0),
            Trait.AESTHETIC_SENSITIVITY: TraitEstimate(score=0.5, confidence=1.0),
        }
    )
    state = {
        "profile": profile.model_dump(mode="json"),
        "questionnaire_baseline": {
            "contemplation": {"score": 0.5, "confidence": 1.0},
            "aesthetic_sensitivity": {"score": 0.5, "confidence": 1.0},
        },
        "active_swipe_feedback": {
            "seen": {"direction": "positive", "poi_tags": ["quiet"]},
        },
        "pois": [
            _raw_poi("museum", "art_or_architecture"),
            _raw_poi("garden", "quiet"),
            _raw_poi("seen", "quiet"),
        ],
    }

    result = build_discovery_swipe_subgraph(base_step=0.1).invoke(state)

    # Without the swipe both POIs tie at 0.5; the swipe lifts contemplation above it.
    assert [card["poi"]["id"] for card in result["cards"]] == ["garden", "museum"]
    assert result["cards"][0]["matched_traits"] == ["contemplation"]


def test_discovery_node_feeds_the_deck_when_provided() -> None:
    calls = []

    def fake_discovery(state: dict) -> dict:
        calls.append(state["profile"])
        return {"pois": [_raw_poi("garden", "quiet")]}

    graph = build_discovery_swipe_subgraph(base_step=0.1, poi_discovery=fake_discovery)
    result = graph.invoke({"profile": Profile().model_dump(mode="json")})

    assert len(calls) == 1
    assert [card["poi"]["id"] for card in result["cards"]] == ["garden"]
