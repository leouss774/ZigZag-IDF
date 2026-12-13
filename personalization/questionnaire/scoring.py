from collections.abc import Mapping

from shared.constants import Trait
from shared.schemas.profile import TraitEstimate

from personalization.questionnaire.questions import QUESTIONNAIRE

_QUESTION_BY_ID = {question.question_id: question for question in QUESTIONNAIRE}
_QUESTION_COUNT_BY_TRAIT = {
    trait: sum(trait in question.traits for question in QUESTIONNAIRE)
    for trait in Trait
}


def score_questionnaire(
    answers: Mapping[str, int | None],
) -> dict[Trait, TraitEstimate]:
    """Score answered questionnaire items and omit traits with no evidence."""
    unknown_question_ids = set(answers) - _QUESTION_BY_ID.keys()
    if unknown_question_ids:
        unknown = ", ".join(sorted(unknown_question_ids))
        raise ValueError(f"Unknown questionnaire question ID(s): {unknown}")

    normalized_by_trait: dict[Trait, list[float]] = {trait: [] for trait in Trait}
    for question_id, answer in answers.items():
        if answer is None:
            continue
        if isinstance(answer, bool) or not isinstance(answer, int) or not 1 <= answer <= 5:
            raise ValueError(f"Answer for {question_id!r} must be an integer from 1 to 5")

        normalized_score = (answer - 1) / 4
        for trait in _QUESTION_BY_ID[question_id].traits:
            normalized_by_trait[trait].append(normalized_score)

    estimates: dict[Trait, TraitEstimate] = {}
    for trait, scores in normalized_by_trait.items():
        if not scores:
            continue
        estimates[trait] = TraitEstimate(
            score=sum(scores) / len(scores),
            confidence=len(scores) / _QUESTION_COUNT_BY_TRAIT[trait],
        )

    return estimates
