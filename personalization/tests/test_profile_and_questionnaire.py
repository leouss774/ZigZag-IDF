from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from personalization.questionnaire.questions import QUESTIONNAIRE
from personalization.questionnaire.scoring import score_questionnaire
from shared.constants import Archetype, Trait
from shared.schemas.profile import Profile, TraitEstimate


def test_questionnaire_contains_all_items_and_each_trait_has_two_indicators() -> None:
    assert len(QUESTIONNAIRE) == 14
    for trait in Trait:
        assert sum(trait in question.traits for question in QUESTIONNAIRE) >= 2


def test_scoring_normalizes_answers_and_calculates_coverage_confidence() -> None:
    estimates = score_questionnaire(
        {
            "adjective.exploration": 5,
            "scenario.01": 1,
            "scenario.02": 3,
        }
    )

    assert estimates[Trait.EXPLORATION].score == pytest.approx(0.5)
    assert estimates[Trait.EXPLORATION].confidence == 1.0
    assert estimates[Trait.NOVELTY_SEEKING].score == pytest.approx(0.25)
    assert estimates[Trait.NOVELTY_SEEKING].confidence == pytest.approx(2 / 5)


def test_missing_answers_are_ignored_and_unanswered_traits_remain_unknown() -> None:
    estimates = score_questionnaire(
        {
            "adjective.exploration": 3,
            "scenario.01": None,
        }
    )

    assert estimates[Trait.EXPLORATION].score == 0.5
    assert estimates[Trait.EXPLORATION].confidence == pytest.approx(1 / 3)
    assert Trait.SOCIABILITY not in estimates


@pytest.mark.parametrize("answer", [0, 6, True, 2.5, "4"])
def test_invalid_answers_are_rejected(answer: object) -> None:
    with pytest.raises(ValueError, match="integer from 1 to 5"):
        score_questionnaire({"adjective.exploration": answer})  # type: ignore[dict-item]


def test_unknown_question_id_is_rejected() -> None:
    with pytest.raises(ValueError, match="Unknown questionnaire question ID"):
        score_questionnaire({"unknown.question": 3})


def test_profile_uses_defaults_and_normalizes_timestamps_to_utc() -> None:
    local_timestamp = datetime(2026, 1, 1, 12, tzinfo=timezone(timedelta(hours=2)))
    profile = Profile(
        created_at=local_timestamp,
        updated_at=local_timestamp,
        traits={Trait.EXPLORATION: TraitEstimate(score=0.5, confidence=1.0)},
    )

    assert profile.profile_id
    assert profile.created_at.utcoffset() == timedelta(0)
    assert profile.updated_at.utcoffset() == timedelta(0)
    assert profile.primary_archetype is None
    assert profile.secondary_archetype is None
    assert profile.traits[Trait.EXPLORATION].score == 0.5


def test_profile_rejects_out_of_range_trait_scores() -> None:
    with pytest.raises(ValidationError):
        TraitEstimate(score=1.1, confidence=0.5)


def test_profile_rejects_duplicate_archetypes() -> None:
    with pytest.raises(ValidationError, match="must be different"):
        Profile(
            primary_archetype=Archetype.CURIOUS_EXPLORER,
            secondary_archetype=Archetype.CURIOUS_EXPLORER,
        )
