"""Propose deterministic profile updates from POI feedback."""

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from math import isfinite

from personalization.affinity import trait_relevance_for_tags
from shared.constants import Trait
from shared.schemas.profile import TraitEstimate
from shared.schemas.swipe import SwipeDirection

# Calibrated in evaluation/calibration.py: the smallest candidate (0.02, 0.05, 0.1)
# for which 3 swipes are noticeable and a single swipe moves a trait by less than 0.05.
DEFAULT_BASE_STEP = 0.05


@dataclass(frozen=True)
class SwipeFeedback:
    direction: SwipeDirection
    poi_tags: tuple[str, ...]


def propose_swipe_updates(
    questionnaire_baseline: Mapping[Trait, TraitEstimate],
    active_feedback: Mapping[str, SwipeFeedback],
    *,
    base_step: float,
) -> dict[Trait, TraitEstimate]:
    """Propose updated known traits from the latest feedback for each POI."""
    if isinstance(base_step, bool) or not isinstance(base_step, (int, float)):
        raise TypeError("base_step must be a number")
    if not isfinite(base_step) or not 0 <= base_step <= 1:
        raise ValueError("base_step must be finite and between 0 and 1")

    adjustments: defaultdict[Trait, float] = defaultdict(float)
    for feedback in active_feedback.values():
        if not isinstance(feedback.direction, SwipeDirection):
            raise TypeError("feedback direction must be a SwipeDirection")
        relevance = trait_relevance_for_tags(feedback.poi_tags)
        for trait, mapping_weight in relevance.items():
            if trait in questionnaire_baseline:
                adjustments[trait] += feedback.direction.sign * base_step * mapping_weight

    # Every trait touched by active feedback is proposed, even when its adjustments
    # cancel out: the profile may still hold an older adjusted score to overwrite.
    return {
        trait: TraitEstimate(
            score=min(1.0, max(0.0, questionnaire_baseline[trait].score + adjustment)),
            confidence=questionnaire_baseline[trait].confidence,
        )
        for trait, adjustment in adjustments.items()
    }
