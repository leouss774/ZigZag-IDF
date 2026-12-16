import pytest

from evaluation.calibration import (
    CANDIDATE_STEPS,
    START_SCORES,
    STRONG_TAG,
    WEAK_TAG,
    meets_criteria,
    select_base_step,
    shift,
)
from personalization.learning import DEFAULT_BASE_STEP, SwipeFeedback, propose_swipe_updates
from shared.constants import Trait
from shared.schemas.profile import TraitEstimate
from shared.schemas.swipe import SwipeDirection


def test_default_step_is_the_smallest_candidate_meeting_the_criteria() -> None:
    assert select_base_step() == DEFAULT_BASE_STEP == 0.05
    assert not meets_criteria(0.02)  # 3 swipes move too little to be noticed
    assert not meets_criteria(0.1)  # one swipe already moves almost 0.1


@pytest.mark.parametrize("step", CANDIDATE_STEPS)
@pytest.mark.parametrize("start", START_SCORES)
def test_scores_move_with_feedback_stronger_mappings_more_and_stay_bounded(
    step: float, start: float
) -> None:
    positive = [shift(step, signals=n, start=start) for n in (1, 3, 5)]
    negative = shift(step, signals=5, start=start, direction=SwipeDirection.NEGATIVE)

    assert 0 < positive[0] <= positive[1] <= positive[2]
    assert negative < 0
    assert shift(step, tag=STRONG_TAG, start=start) > shift(step, tag=WEAK_TAG, start=start)
    assert 0 <= start + positive[2] <= 1 and 0 <= start + negative <= 1


def test_unknown_trait_stays_unknown_and_confidence_is_unchanged() -> None:
    baseline = {Trait.EXPLORATION: TraitEstimate(score=0.5, confidence=0.6)}
    feedback = {
        "poi": SwipeFeedback(direction=SwipeDirection.POSITIVE, poi_tags=("less_touristy", "quiet"))
    }

    updated = propose_swipe_updates(baseline, feedback, base_step=DEFAULT_BASE_STEP)

    assert set(updated) == {Trait.EXPLORATION}
    assert updated[Trait.EXPLORATION].confidence == 0.6


def test_replacing_a_response_does_not_stack_the_previous_one() -> None:
    baseline = {Trait.EXPLORATION: TraitEstimate(score=0.5, confidence=1.0)}
    replaced = {"poi": SwipeFeedback(direction=SwipeDirection.NEGATIVE, poi_tags=(STRONG_TAG,))}

    updated = propose_swipe_updates(baseline, replaced, base_step=DEFAULT_BASE_STEP)

    assert updated[Trait.EXPLORATION].score == pytest.approx(0.5 - DEFAULT_BASE_STEP * 0.8)
