"""Build or refresh a profile from questionnaire answers."""

from collections.abc import Mapping
from datetime import UTC, datetime

from personalization.archetypes import assign_archetypes
from personalization.questionnaire import score_questionnaire
from shared.constants import Trait
from shared.schemas.profile import Profile, QuestionnaireSubmission, TraitEstimate


def build_questionnaire_profile(
    answers: Mapping[str, int | None],
    existing: Profile | None = None,
) -> tuple[Profile, dict[Trait, TraitEstimate]]:
    """Return the profile and its questionnaire baseline for a full set of answers.

    The baseline replaces any previous one; swipe adjustments are recomputed from it
    later by the feedback learner, so they are not carried over here. An existing
    profile keeps its identity and only gets a new ``updated_at`` if its traits change.
    """
    submission = QuestionnaireSubmission(answers=dict(answers))
    baseline = score_questionnaire(submission.answers)

    if existing is None:
        profile = Profile(traits=baseline)
    elif existing.traits == baseline:
        profile = existing
    else:
        profile = existing.model_copy(update={"traits": baseline, "updated_at": datetime.now(UTC)})

    primary, secondary = assign_archetypes(profile)
    profile = profile.model_copy(
        update={"primary_archetype": primary, "secondary_archetype": secondary}
    )
    return profile, baseline
