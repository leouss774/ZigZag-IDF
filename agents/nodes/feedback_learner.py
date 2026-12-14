"""User feedback learning agent."""

from collections.abc import Callable, Mapping
from typing import Any

from personalization.learning import (
    SwipeDirection,
    SwipeFeedback,
    propose_swipe_updates,
)
from shared.constants import Trait
from shared.schemas.profile import TraitEstimate
from shared.state import TripState


def create_feedback_learner_node(
    *,
    base_step: float,
) -> Callable[[TripState], dict[str, Any]]:
    """Create a graph node that proposes trait updates without applying them."""

    def feedback_learner_node(state: TripState) -> dict[str, Any]:
        raw_feedback = state.get("active_swipe_feedback", {})
        if not raw_feedback:
            return {}

        raw_baseline = state.get("questionnaire_baseline")
        if raw_baseline is None:
            raise ValueError("questionnaire_baseline is required when swipe feedback exists")

        baseline = {
            Trait(trait_id): TraitEstimate.model_validate(estimate)
            for trait_id, estimate in raw_baseline.items()
        }
        feedback = {
            poi_id: _parse_feedback(payload)
            for poi_id, payload in raw_feedback.items()
        }
        updates = propose_swipe_updates(
            baseline,
            feedback,
            base_step=base_step,
        )
        if not updates:
            return {}

        return {
            "profile_updates": {
                trait.value: estimate.model_dump(mode="json")
                for trait, estimate in updates.items()
            }
        }

    return feedback_learner_node


def _parse_feedback(payload: Mapping[str, Any]) -> SwipeFeedback:
    direction = SwipeDirection(payload["direction"])
    tags = payload["poi_tags"]
    if not isinstance(tags, list) or any(not isinstance(tag, str) for tag in tags):
        raise TypeError("poi_tags must be a list of strings")
    return SwipeFeedback(direction=direction, poi_tags=tuple(tags))
