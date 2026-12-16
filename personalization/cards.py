"""Compose swipe cards with short, grounded explanations."""

from personalization.affinity import trait_relevance_for_tags
from shared.constants import Trait
from shared.schemas.card import Card
from shared.schemas.poi import POI
from shared.schemas.profile import Profile

# A trait is cited as a reason only if the profile actually leans towards it.
MIN_MATCHED_SCORE = 0.5
MAX_MATCHED_TRAITS = 2

_TRAIT_PHRASES: dict[str, dict[Trait, str]] = {
    "fr": {
        Trait.EXPLORATION: "votre goût de la découverte",
        Trait.SOCIABILITY: "votre envie de partage",
        Trait.CONTEMPLATION: "votre goût du calme",
        Trait.AESTHETIC_SENSITIVITY: "votre sensibilité à l'art et aux beaux paysages",
        Trait.NOVELTY_SEEKING: "votre attrait pour l'insolite",
        Trait.COMFORT: "votre besoin de confort",
    },
    "en": {
        Trait.EXPLORATION: "your taste for discovery",
        Trait.SOCIABILITY: "your love of shared experiences",
        Trait.CONTEMPLATION: "your taste for calm",
        Trait.AESTHETIC_SENSITIVITY: "your eye for art and scenery",
        Trait.NOVELTY_SEEKING: "your appetite for the unusual",
        Trait.COMFORT: "your preference for comfort",
    },
}
_TEMPLATES = {
    "fr": ("Suggéré pour {reasons}.", " et ", "Une suggestion pour élargir vos découvertes."),
    "en": ("Suggested for {reasons}.", " and ", "A suggestion to broaden your discoveries."),
}
DEFAULT_LANGUAGE = "fr"


def matched_traits(profile: Profile | None, poi: POI) -> list[Trait]:
    """Known, favoured traits the POI maps to, strongest evidence first."""
    if profile is None:
        return []
    weighted = []
    for trait, relevance in trait_relevance_for_tags(poi.tags).items():
        estimate = profile.traits.get(trait)
        if estimate is None or estimate.score < MIN_MATCHED_SCORE or estimate.confidence == 0:
            continue
        weighted.append((relevance * estimate.confidence * estimate.score, trait.value, trait))
    weighted.sort(key=lambda item: (-item[0], item[1]))
    return [trait for _, _, trait in weighted[:MAX_MATCHED_TRAITS]]


def explain(traits: list[Trait], language: str = DEFAULT_LANGUAGE) -> str:
    lang = language if language in _TEMPLATES else DEFAULT_LANGUAGE
    template, joiner, generic = _TEMPLATES[lang]
    if not traits:
        return generic
    return template.format(reasons=joiner.join(_TRAIT_PHRASES[lang][t] for t in traits))


def compose_card(
    poi: POI,
    profile: Profile | None,
    affinity: float | None,
    language: str = DEFAULT_LANGUAGE,
) -> Card:
    traits = matched_traits(profile, poi)
    return Card(
        poi=poi,
        explanation=explain(traits, language),
        affinity_score=affinity,
        matched_traits=traits,
    )
