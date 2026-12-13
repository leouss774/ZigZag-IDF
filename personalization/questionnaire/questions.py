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
        text="I enjoy discovering neighborhoods and places I have not been to before.",
        traits=(Trait.EXPLORATION,),
        kind=QuestionKind.SELF_ASSESSMENT,
    ),
    Question(
        question_id="adjective.sociability",
        text="I enjoy lively activities that I can share with other people.",
        traits=(Trait.SOCIABILITY,),
        kind=QuestionKind.SELF_ASSESSMENT,
    ),
    Question(
        question_id="adjective.contemplation",
        text="I prefer taking my time rather than visiting as many places as possible.",
        traits=(Trait.CONTEMPLATION,),
        kind=QuestionKind.SELF_ASSESSMENT,
    ),
    Question(
        question_id="adjective.aesthetic_sensitivity",
        text="Architecture, art, or beautiful scenery influences my choices.",
        traits=(Trait.AESTHETIC_SENSITIVITY,),
        kind=QuestionKind.SELF_ASSESSMENT,
    ),
    Question(
        question_id="adjective.novelty_seeking",
        text="I enjoy trying original or unusual experiences.",
        traits=(Trait.NOVELTY_SEEKING,),
        kind=QuestionKind.SELF_ASSESSMENT,
    ),
    Question(
        question_id="adjective.comfort",
        text="I prefer activities that are easy to access and not too tiring.",
        traits=(Trait.COMFORT,),
        kind=QuestionKind.SELF_ASSESSMENT,
    ),
    Question(
        question_id="scenario.01",
        text="Explore an unfamiliar neighborhood freely, without a set route.",
        traits=(Trait.EXPLORATION, Trait.NOVELTY_SEEKING),
        kind=QuestionKind.SCENARIO,
    ),
    Question(
        question_id="scenario.02",
        text="Visit an unusual place that is little known to tourists.",
        traits=(Trait.NOVELTY_SEEKING, Trait.EXPLORATION),
        kind=QuestionKind.SCENARIO,
    ),
    Question(
        question_id="scenario.03",
        text="Take time to observe the architecture of a monument.",
        traits=(Trait.AESTHETIC_SENSITIVITY, Trait.CONTEMPLATION),
        kind=QuestionKind.SCENARIO,
    ),
    Question(
        question_id="scenario.04",
        text="Take part in a lively activity with other visitors.",
        traits=(Trait.SOCIABILITY,),
        kind=QuestionKind.SCENARIO,
    ),
    Question(
        question_id="scenario.05",
        text="Take a break in a park instead of adding another visit to the schedule.",
        traits=(Trait.CONTEMPLATION, Trait.COMFORT),
        kind=QuestionKind.SCENARIO,
    ),
    Question(
        question_id="scenario.06",
        text="Discover an original exhibition or artistic activity.",
        traits=(Trait.AESTHETIC_SENSITIVITY, Trait.NOVELTY_SEEKING),
        kind=QuestionKind.SCENARIO,
    ),
    Question(
        question_id="scenario.07",
        text="Share a tasting or workshop with a small group.",
        traits=(Trait.SOCIABILITY, Trait.NOVELTY_SEEKING),
        kind=QuestionKind.SCENARIO,
    ),
    Question(
        question_id="scenario.08",
        text="Choose an outing with beautiful scenery, little walking, and breaks.",
        traits=(
            Trait.AESTHETIC_SENSITIVITY,
            Trait.COMFORT,
            Trait.CONTEMPLATION,
        ),
        kind=QuestionKind.SCENARIO,
    ),
)
