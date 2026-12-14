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
