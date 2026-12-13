import pytest

from agents.nodes.feedback_learner import create_feedback_learner_node


def test_feedback_learner_emits_updates_without_mutating_the_profile() -> None:
    state = {
        "questionnaire_baseline": {
            "exploration": {"score": 0.5, "confidence": 0.8},
        },
        "active_swipe_feedback": {
            "poi-1": {
                "direction": "positive",
                "poi_tags": ["less_touristy"],
            },
        },
        "profile": {"traits": {"exploration": {"score": 0.5, "confidence": 0.8}}},
    }

    updates = create_feedback_learner_node(base_step=0.1)(state)

    assert updates == {
        "profile_updates": {
            "exploration": {"score": pytest.approx(0.58), "confidence": 0.8},
        }
    }
    assert state["profile"]["traits"]["exploration"]["score"] == 0.5


def test_feedback_learner_returns_no_update_without_active_feedback() -> None:
    assert create_feedback_learner_node(base_step=0.1)({"profile": {}}) == {}


def test_feedback_learner_requires_questionnaire_baseline_for_feedback() -> None:
    state = {
        "active_swipe_feedback": {
            "poi-1": {"direction": "positive", "poi_tags": ["less_touristy"]},
        }
    }

    with pytest.raises(ValueError, match="questionnaire_baseline is required"):
        create_feedback_learner_node(base_step=0.1)(state)


def test_feedback_learner_ignores_unknown_tags_without_proposing_an_update() -> None:
    state = {
        "questionnaire_baseline": {
            "exploration": {"score": 0.5, "confidence": 1.0},
        },
        "active_swipe_feedback": {
            "poi-1": {"direction": "positive", "poi_tags": ["unmapped"]},
        },
    }

    assert create_feedback_learner_node(base_step=0.1)(state) == {}


def test_feedback_learner_rejects_malformed_poi_tags() -> None:
    state = {
        "questionnaire_baseline": {
            "exploration": {"score": 0.5, "confidence": 1.0},
        },
        "active_swipe_feedback": {
            "poi-1": {"direction": "positive", "poi_tags": [123]},
        },
    }

    with pytest.raises(TypeError, match="poi_tags must be a list of strings"):
        create_feedback_learner_node(base_step=0.1)(state)
