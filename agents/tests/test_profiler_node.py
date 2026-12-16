from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from agents.nodes.profiler import profiler_node
from personalization.questionnaire import QUESTIONNAIRE
from shared.constants import Archetype, Trait
from shared.schemas.profile import Profile, TraitEstimate

EXPLORER_TRAITS = {Trait.EXPLORATION, Trait.NOVELTY_SEEKING}


def explorer_answers() -> dict[str, int | None]:
    """Answer 5 to exploration/novelty questions and 1 to everything else."""
    return {
        question.question_id: 5 if EXPLORER_TRAITS & set(question.traits) else 1
        for question in QUESTIONNAIRE
    }


def test_profiler_does_nothing_without_answers() -> None:
    assert profiler_node({}) == {}


def test_profiler_creates_profile_and_baseline() -> None:
    result = profiler_node({"questionnaire_answers": explorer_answers()})

    profile = Profile.model_validate(result["profile"])
    assert set(profile.traits) == set(Trait)
    assert profile.traits[Trait.EXPLORATION].score == 1.0
    assert profile.traits[Trait.EXPLORATION].confidence == 1.0
    assert profile.primary_archetype is Archetype.CURIOUS_EXPLORER
    assert result["questionnaire_baseline"]["exploration"] == {"score": 1.0, "confidence": 1.0}
    assert result["profile_updates"] == {}


def test_skipped_answers_leave_traits_unknown() -> None:
    answers = {question.question_id: None for question in QUESTIONNAIRE}
    answers["adjective.exploration"] = 4

    profile = Profile.model_validate(profiler_node({"questionnaire_answers": answers})["profile"])

    assert set(profile.traits) == {Trait.EXPLORATION}
    assert profile.traits[Trait.EXPLORATION].confidence < 1.0
    assert profile.primary_archetype is None


def test_retake_keeps_identity_and_resets_swipe_adjustments() -> None:
    created_at = datetime.now(UTC) - timedelta(days=1)
    existing = Profile(
        traits={Trait.EXPLORATION: TraitEstimate(score=0.3, confidence=1.0)},
        created_at=created_at,
        updated_at=created_at,
    )
    state = {
        "profile": existing.model_dump(mode="json"),
        "questionnaire_answers": explorer_answers(),
        "profile_updates": {"exploration": {"score": 0.35, "confidence": 1.0}},
    }

    result = profiler_node(state)
    profile = Profile.model_validate(result["profile"])

    assert profile.profile_id == existing.profile_id
    assert profile.created_at == existing.created_at
    assert profile.updated_at > existing.updated_at
    assert profile.traits[Trait.EXPLORATION].score == 1.0
    assert result["profile_updates"] == {}


def test_unchanged_answers_keep_updated_at() -> None:
    first = profiler_node({"questionnaire_answers": explorer_answers()})["profile"]
    second = profiler_node({"profile": first, "questionnaire_answers": explorer_answers()})

    assert second["profile"]["updated_at"] == first["updated_at"]


@pytest.mark.parametrize(
    ("answers", "error"),
    [
        ({"adjective.exploration": 6}, ValidationError),
        ({"unknown.question": 3}, ValueError),
    ],
)
def test_invalid_answers_are_rejected(answers: dict[str, int], error: type[Exception]) -> None:
    with pytest.raises(error):
        profiler_node({"questionnaire_answers": answers})
