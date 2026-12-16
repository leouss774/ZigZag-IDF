"""User profiling agent: turns questionnaire answers into a profile, without an LLM."""

from typing import Any

from personalization.profiling import build_questionnaire_profile
from shared.schemas.profile import Profile
from shared.state import TripState


def profiler_node(state: TripState) -> dict[str, Any]:
    """Score submitted answers into the profile and the questionnaire baseline."""
    answers = state.get("questionnaire_answers")
    if answers is None:
        return {}

    raw_profile = state.get("profile")
    existing = Profile.model_validate(raw_profile) if raw_profile is not None else None
    profile, baseline = build_questionnaire_profile(answers, existing)

    return {
        "profile": profile.model_dump(mode="json"),
        "questionnaire_baseline": {
            trait.value: estimate.model_dump(mode="json") for trait, estimate in baseline.items()
        },
        # Pending swipe proposals were computed against the previous baseline.
        "profile_updates": {},
    }
