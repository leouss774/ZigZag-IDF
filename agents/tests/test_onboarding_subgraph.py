from datetime import UTC, datetime, timedelta

import pytest

from agents.graph.subgraphs.onboarding import build_onboarding_subgraph
from personalization.questionnaire import QUESTIONNAIRE
from shared.constants import Archetype, Trait
from shared.schemas.profile import Profile, TraitEstimate

BASE_STEP = 0.1


def neutral_answers() -> dict[str, int | None]:
    return {question.question_id: 3 for question in QUESTIONNAIRE}


def test_onboarding_creates_profile_from_answers() -> None:
    result = build_onboarding_subgraph(base_step=BASE_STEP).invoke(
        {"questionnaire_answers": neutral_answers()}
    )

    profile = Profile.model_validate(result["profile"])
    assert set(profile.traits) == set(Trait)
    assert all(estimate.score == 0.5 for estimate in profile.traits.values())
    assert result["questionnaire_baseline"]["comfort"] == {"score": 0.5, "confidence": 1.0}
    assert result["profile_updates"] == {}


def test_onboarding_retake_replays_active_swipes_on_new_baseline() -> None:
    created_at = datetime.now(UTC) - timedelta(days=1)
    existing = Profile(
        traits={Trait.EXPLORATION: TraitEstimate(score=0.9, confidence=1.0)},
        created_at=created_at,
        updated_at=created_at,
    )
    state = {
        "profile": existing.model_dump(mode="json"),
        "questionnaire_answers": neutral_answers(),
        "active_swipe_feedback": {
            "poi-1": {"direction": "positive", "poi_tags": ["less_touristy"]},
        },
    }

    result = build_onboarding_subgraph(base_step=BASE_STEP).invoke(state)
    profile = Profile.model_validate(result["profile"])

    # Baseline 0.5 plus one positive swipe: 0.1 * 0.8 (exploration), 0.1 * 0.5 (novelty).
    assert profile.traits[Trait.EXPLORATION].score == pytest.approx(0.58)
    assert profile.traits[Trait.NOVELTY_SEEKING].score == pytest.approx(0.55)
    assert result["questionnaire_baseline"]["exploration"]["score"] == 0.5
    assert profile.profile_id == existing.profile_id
    assert result["profile_updates"] == {}


def test_onboarding_assigns_archetype() -> None:
    answers = {
        question.question_id: 5
        if {Trait.CONTEMPLATION, Trait.COMFORT} & set(question.traits)
        else 1
        for question in QUESTIONNAIRE
    }

    result = build_onboarding_subgraph(base_step=BASE_STEP).invoke(
        {"questionnaire_answers": answers}
    )

    assert Profile.model_validate(result["profile"]).primary_archetype is Archetype.RELAXED_WANDERER


def test_onboarding_is_a_no_op_without_answers() -> None:
    profile = Profile().model_dump(mode="json")

    result = build_onboarding_subgraph(base_step=BASE_STEP).invoke({"profile": profile})

    assert result == {"profile": profile}
