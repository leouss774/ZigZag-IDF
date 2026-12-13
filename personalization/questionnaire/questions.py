from dataclasses import dataclass
from enum import Enum

from shared.constants import Trait


class QuestionKind(str, Enum):
    SELF_ASSESSMENT = "self_assessment"
    SCENARIO = "scenario"


@dataclass(frozen=True)
class Question:
    question_id: str
    text: str
    traits: tuple[Trait, ...]
    kind: QuestionKind


QUESTIONNAIRE: tuple[Question, ...] = (
    Question(
        question_id="adjective.exploration",
        text="J'aime découvrir des quartiers et des lieux que je ne connais pas.",
        traits=(Trait.EXPLORATION,),
        kind=QuestionKind.SELF_ASSESSMENT,
    ),
    Question(
        question_id="adjective.sociability",
        text="J'apprécie les activités animées à partager avec d'autres.",
        traits=(Trait.SOCIABILITY,),
        kind=QuestionKind.SELF_ASSESSMENT,
    ),
    Question(
        question_id="adjective.contemplation",
        text="Je préfère prendre mon temps plutôt que multiplier les visites.",
        traits=(Trait.CONTEMPLATION,),
        kind=QuestionKind.SELF_ASSESSMENT,
    ),
    Question(
        question_id="adjective.aesthetic_sensitivity",
        text="L'architecture, l'art ou les beaux paysages influencent mes choix.",
        traits=(Trait.AESTHETIC_SENSITIVITY,),
        kind=QuestionKind.SELF_ASSESSMENT,
    ),
    Question(
        question_id="adjective.novelty_seeking",
        text="J'aime essayer des expériences originales ou inhabituelles.",
        traits=(Trait.NOVELTY_SEEKING,),
        kind=QuestionKind.SELF_ASSESSMENT,
    ),
    Question(
        question_id="adjective.comfort",
        text="Je préfère les activités faciles d'accès et peu fatigantes.",
        traits=(Trait.COMFORT,),
        kind=QuestionKind.SELF_ASSESSMENT,
    ),
    Question(
        question_id="scenario.01",
        text="Explorer librement un quartier inconnu, sans itinéraire précis.",
        traits=(Trait.EXPLORATION, Trait.NOVELTY_SEEKING),
        kind=QuestionKind.SCENARIO,
    ),
    Question(
        question_id="scenario.02",
        text="Visiter un lieu insolite, peu connu des touristes.",
        traits=(Trait.NOVELTY_SEEKING, Trait.EXPLORATION),
        kind=QuestionKind.SCENARIO,
    ),
    Question(
        question_id="scenario.03",
        text="Prendre le temps d'observer l'architecture d'un monument.",
        traits=(Trait.AESTHETIC_SENSITIVITY, Trait.CONTEMPLATION),
        kind=QuestionKind.SCENARIO,
    ),
    Question(
        question_id="scenario.04",
        text="Participer à une activité animée avec d'autres visiteurs.",
        traits=(Trait.SOCIABILITY,),
        kind=QuestionKind.SCENARIO,
    ),
    Question(
        question_id="scenario.05",
        text="Faire une pause dans un parc plutôt que d'ajouter une visite au programme.",
        traits=(Trait.CONTEMPLATION, Trait.COMFORT),
        kind=QuestionKind.SCENARIO,
    ),
    Question(
        question_id="scenario.06",
        text="Découvrir une exposition ou une activité artistique originale.",
        traits=(Trait.AESTHETIC_SENSITIVITY, Trait.NOVELTY_SEEKING),
        kind=QuestionKind.SCENARIO,
    ),
    Question(
        question_id="scenario.07",
        text="Partager une dégustation ou un atelier en petit groupe.",
        traits=(Trait.SOCIABILITY, Trait.NOVELTY_SEEKING),
        kind=QuestionKind.SCENARIO,
    ),
    Question(
        question_id="scenario.08",
        text="Choisir une sortie avec de beaux paysages, peu de marche et des pauses.",
        traits=(
            Trait.AESTHETIC_SENSITIVITY,
            Trait.COMFORT,
            Trait.CONTEMPLATION,
        ),
        kind=QuestionKind.SCENARIO,
    ),
)
