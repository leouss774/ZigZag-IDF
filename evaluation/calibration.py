"""Calibration of the swipe learning step, following the design's method (section 5).

Run ``python -m evaluation.calibration`` to print the table behind the chosen step.

Selection rule: the smallest candidate step that is
- noticeable: 3 consistent swipes on strongly mapped POIs move a trait by at least
  ``NOTICEABLE_SHIFT``;
- not too fast: a single swipe moves a trait by less than ``MAX_SINGLE_SWIPE_SHIFT``,
  so one tap cannot flip a profile.
"""

from personalization.learning import SwipeFeedback, propose_swipe_updates
from shared.constants import Trait
from shared.schemas.profile import TraitEstimate
from shared.schemas.swipe import SwipeDirection

CANDIDATE_STEPS = (0.02, 0.05, 0.1)
START_SCORES = (0.2, 0.5, 0.8)
SIGNAL_COUNTS = (1, 3, 5)
NOTICEABLE_SHIFT = 0.1
MAX_SINGLE_SWIPE_SHIFT = 0.05

# Strong and weak approved mappings for the same trait (see shared.poi_trait_mapping).
STRONG_TAG = "less_touristy"  # exploration 0.8
WEAK_TAG = "unusual"  # exploration 0.4
TRAIT = Trait.EXPLORATION


def shift(
    base_step: float,
    *,
    tag: str = STRONG_TAG,
    signals: int = 1,
    start: float = 0.5,
    direction: SwipeDirection = SwipeDirection.POSITIVE,
) -> float:
    """Signed change of ``TRAIT`` after ``signals`` swipes on distinct POIs with ``tag``."""
    baseline = {TRAIT: TraitEstimate(score=start, confidence=1.0)}
    feedback = {
        f"poi-{i}": SwipeFeedback(direction=direction, poi_tags=(tag,)) for i in range(signals)
    }
    updated = propose_swipe_updates(baseline, feedback, base_step=base_step)
    return updated[TRAIT].score - start


def meets_criteria(base_step: float) -> bool:
    noticeable = shift(base_step, signals=3) >= NOTICEABLE_SHIFT
    gradual = shift(base_step, signals=1) < MAX_SINGLE_SWIPE_SHIFT
    return noticeable and gradual


def select_base_step(candidates: tuple[float, ...] = CANDIDATE_STEPS) -> float | None:
    return next((step for step in sorted(candidates) if meets_criteria(step)), None)


def calibration_table() -> list[dict[str, object]]:
    rows = []
    for step in CANDIDATE_STEPS:
        for tag in (STRONG_TAG, WEAK_TAG):
            for start in START_SCORES:
                rows.append(
                    {
                        "step": step,
                        "tag": tag,
                        "start": start,
                        **{
                            f"+{n}": round(shift(step, tag=tag, signals=n, start=start), 3)
                            for n in SIGNAL_COUNTS
                        },
                        "-5": round(
                            shift(
                                step,
                                tag=tag,
                                signals=5,
                                start=start,
                                direction=SwipeDirection.NEGATIVE,
                            ),
                            3,
                        ),
                    }
                )
    return rows


if __name__ == "__main__":
    for row in calibration_table():
        print(row)
    print("selected base_step:", select_base_step())
