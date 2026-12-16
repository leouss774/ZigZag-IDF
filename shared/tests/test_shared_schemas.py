from datetime import UTC, datetime, timedelta, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from shared.constants import Trait
from shared.schemas.card import Card
from shared.schemas.poi import POI
from shared.schemas.profile import Profile, QuestionnaireSubmission, TraitEstimate
from shared.schemas.swipe import SwipeAction, SwipeDirection, SwipeEvent


def _swipe(action: SwipeAction, **overrides: object) -> SwipeEvent:
    fields: dict[str, object] = {"profile_id": uuid4(), "poi_id": "poi-1", "action": action}
    return SwipeEvent.model_validate({**fields, **overrides})


def test_swipe_direction_is_none_only_for_pass() -> None:
    assert _swipe(SwipeAction.POSITIVE).direction is SwipeDirection.POSITIVE
    assert _swipe(SwipeAction.NEGATIVE).direction is SwipeDirection.NEGATIVE
    assert _swipe(SwipeAction.PASS).direction is None


def test_swipe_direction_sign() -> None:
    assert SwipeDirection.POSITIVE.sign == 1
    assert SwipeDirection.NEGATIVE.sign == -1


def test_swipe_event_normalizes_timestamp_to_utc() -> None:
    paris = timezone(timedelta(hours=1))
    event = _swipe(SwipeAction.POSITIVE, created_at=datetime(2026, 12, 16, 10, tzinfo=paris))
    assert event.created_at == datetime(2026, 12, 16, 9, tzinfo=UTC)
    assert event.created_at.tzinfo is UTC


def test_swipe_event_rejects_naive_timestamp_and_empty_poi() -> None:
    with pytest.raises(ValidationError):
        _swipe(SwipeAction.POSITIVE, created_at=datetime(2026, 12, 16, 10))
    with pytest.raises(ValidationError):
        _swipe(SwipeAction.POSITIVE, poi_id="")


def test_swipe_event_round_trips_with_same_event_id() -> None:
    event = _swipe(SwipeAction.NEGATIVE, poi_tags=["quiet"])
    assert SwipeEvent.model_validate(event.model_dump(mode="json")) == event


def test_card_affinity_is_bounded_and_optional() -> None:
    poi = POI(id="poi-1", name="Test", latitude=48.85, longitude=2.35)
    assert Card(poi=poi).affinity_score is None
    card = Card(poi=poi, affinity_score=0.7, matched_traits=["contemplation"])
    assert card.matched_traits == [Trait.CONTEMPLATION]
    with pytest.raises(ValidationError):
        Card(poi=poi, affinity_score=1.2)


def test_profile_completion_is_mean_confidence_over_all_traits() -> None:
    assert Profile().completion == 0.0
    profile = Profile(
        traits={
            Trait.EXPLORATION: TraitEstimate(score=0.8, confidence=1.0),
            Trait.COMFORT: TraitEstimate(score=0.2, confidence=0.5),
        }
    )
    assert profile.completion == pytest.approx(1.5 / len(Trait))
    full = Profile(traits={trait: TraitEstimate(score=0.5, confidence=1.0) for trait in Trait})
    assert full.completion == 1.0
    assert "completion" not in profile.model_dump()


def test_questionnaire_submission_keeps_skipped_answers_missing() -> None:
    submission = QuestionnaireSubmission(answers={"adj_exploration": 5, "scn_park": None})
    assert submission.answers == {"adj_exploration": 5, "scn_park": None}


@pytest.mark.parametrize("answer", [0, 6, True, "3", 2.5])
def test_questionnaire_submission_rejects_off_scale_answers(answer: object) -> None:
    with pytest.raises(ValidationError):
        QuestionnaireSubmission(answers={"adj_exploration": answer})
