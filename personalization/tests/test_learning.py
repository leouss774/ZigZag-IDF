import pytest

from personalization.learning import (
    SwipeDirection,
    SwipeFeedback,
    propose_swipe_updates,
)
from shared.constants import Trait
from shared.schemas.profile import TraitEstimate


def test_positive_and_negative_feedback_recompute_from_questionnaire_baseline() -> None:
    baseline = {
        Trait.EXPLORATION: TraitEstimate(score=0.5, confidence=0.8),
    }
    active_feedback = {
        "poi-positive": SwipeFeedback(
            direction=SwipeDirection.POSITIVE,
            poi_tags=("less_touristy",),
        ),
        "poi-negative": SwipeFeedback(
            direction=SwipeDirection.NEGATIVE,
            poi_tags=("unusual",),
        ),
    }

    updates = propose_swipe_updates(
        baseline,
        active_feedback,
        base_step=0.1,
    )

    assert updates[Trait.EXPLORATION].score == pytest.approx(0.54)
    assert updates[Trait.EXPLORATION].confidence == 0.8


def test_multiple_tags_for_a_trait_use_only_the_strongest_mapping() -> None:
    baseline = {
        Trait.EXPLORATION: TraitEstimate(score=0.5, confidence=1.0),
    }
    active_feedback = {
        "poi-1": SwipeFeedback(
            direction=SwipeDirection.POSITIVE,
            poi_tags=("less_touristy", "unusual"),
        ),
    }

    updates = propose_swipe_updates(baseline, active_feedback, base_step=0.1)

    assert updates[Trait.EXPLORATION].score == pytest.approx(0.58)


def test_unknown_traits_and_unknown_tags_do_not_create_profile_scores() -> None:
    active_feedback = {
        "poi-1": SwipeFeedback(
            direction=SwipeDirection.POSITIVE,
            poi_tags=("less_touristy", "unrecognized"),
        ),
    }

    assert propose_swipe_updates({}, active_feedback, base_step=0.1) == {}
    assert (
        propose_swipe_updates(
            {Trait.EXPLORATION: TraitEstimate(score=0.5, confidence=1.0)},
            {
                "poi-1": SwipeFeedback(
                    direction=SwipeDirection.POSITIVE,
                    poi_tags=("unrecognized",),
                )
            },
            base_step=0.1,
        )
        == {}
    )


def test_latest_feedback_replaces_previous_feedback_for_the_same_poi() -> None:
    baseline = {
        Trait.EXPLORATION: TraitEstimate(score=0.5, confidence=1.0),
    }
    latest_feedback = {
        "poi-1": SwipeFeedback(
            direction=SwipeDirection.NEGATIVE,
            poi_tags=("less_touristy",),
        ),
    }

    updates = propose_swipe_updates(baseline, latest_feedback, base_step=0.1)

    assert updates[Trait.EXPLORATION].score == pytest.approx(0.42)


@pytest.mark.parametrize("base_step", [0.02, 0.05, 0.1])
def test_candidate_steps_accumulate_over_distinct_pois(base_step: float) -> None:
    baseline = {
        Trait.EXPLORATION: TraitEstimate(score=0.5, confidence=1.0),
    }
    active_feedback = {
        f"poi-{index}": SwipeFeedback(
            direction=SwipeDirection.POSITIVE,
            poi_tags=("less_touristy",),
        )
        for index in range(1, 6)
    }

    updates = propose_swipe_updates(
        baseline,
        active_feedback,
        base_step=base_step,
    )

    assert updates[Trait.EXPLORATION].score == pytest.approx(0.5 + 5 * base_step * 0.8)


@pytest.mark.parametrize("base_step", [-0.01, 1.01, float("nan"), float("inf")])
def test_out_of_range_base_step_is_rejected(base_step: float) -> None:
    with pytest.raises(ValueError, match="base_step"):
        propose_swipe_updates({}, {}, base_step=base_step)


@pytest.mark.parametrize("base_step", ["0.1", True])
def test_non_numeric_base_step_is_rejected(base_step: object) -> None:
    with pytest.raises(TypeError, match="base_step"):
        propose_swipe_updates({}, {}, base_step=base_step)  # type: ignore[arg-type]


def test_invalid_feedback_direction_is_rejected() -> None:
    invalid_feedback = SwipeFeedback(
        direction="positive",  # type: ignore[arg-type]
        poi_tags=("less_touristy",),
    )

    with pytest.raises(TypeError, match="SwipeDirection"):
        propose_swipe_updates(
            {Trait.EXPLORATION: TraitEstimate(score=0.5, confidence=1.0)},
            {"poi-1": invalid_feedback},
            base_step=0.1,
        )


def test_feedback_is_clamped_and_preserves_questionnaire_confidence() -> None:
    baseline = {
        Trait.EXPLORATION: TraitEstimate(score=0.98, confidence=0.6),
    }
    active_feedback = {
        f"poi-{index}": SwipeFeedback(
            direction=SwipeDirection.POSITIVE,
            poi_tags=("less_touristy",),
        )
        for index in range(1, 4)
    }

    updates = propose_swipe_updates(
        baseline,
        active_feedback,
        base_step=0.1,
    )

    assert updates[Trait.EXPLORATION].score == 1.0
    assert updates[Trait.EXPLORATION].confidence == 0.6


def test_cancelling_feedback_still_proposes_the_baseline_score() -> None:
    baseline = {Trait.CONTEMPLATION: TraitEstimate(score=0.5, confidence=1.0)}
    active_feedback = {
        "poi-1": SwipeFeedback(direction=SwipeDirection.POSITIVE, poi_tags=("quiet",)),
        "poi-2": SwipeFeedback(direction=SwipeDirection.NEGATIVE, poi_tags=("quiet",)),
    }

    proposed = propose_swipe_updates(baseline, active_feedback, base_step=0.1)

    assert proposed == {Trait.CONTEMPLATION: TraitEstimate(score=0.5, confidence=1.0)}
