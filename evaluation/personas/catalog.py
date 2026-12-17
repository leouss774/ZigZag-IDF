"""Synthetic personas for evaluating profiling, swipe learning and ranking.

The four main personas come from the specification (section 3); the edge personas
cover the validation criteria of the personalization design (section 7). Answers
are hand-written, not derived from the expected results, so the checks are real.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from shared.constants import Archetype, Trait
from shared.schemas.swipe import SwipeAction

_TRAIT_ORDER = (
    Trait.EXPLORATION,
    Trait.SOCIABILITY,
    Trait.CONTEMPLATION,
    Trait.AESTHETIC_SENSITIVITY,
    Trait.NOVELTY_SEEKING,
    Trait.COMFORT,
)


def answers(
    adjectives: tuple[int | None, ...], scenarios: tuple[int | None, ...]
) -> dict[str, int | None]:
    """Answers keyed by question ID: 6 adjectives (trait order above), 8 scenarios."""
    assert len(adjectives) == 6 and len(scenarios) == 8
    keyed = {f"adjective.{t.value}": a for t, a in zip(_TRAIT_ORDER, adjectives, strict=True)}
    keyed |= {f"scenario.{i:02d}": a for i, a in enumerate(scenarios, start=1)}
    return keyed


@dataclass(frozen=True)
class SwipeStep:
    poi_tags: tuple[str, ...]
    action: SwipeAction


@dataclass(frozen=True)
class Persona:
    persona_id: str
    summary: str
    answers: Mapping[str, int | None]
    # Declared in TripConfig; never inferred from the profile or from swipes.
    hard_constraints: Mapping[str, Any] = field(default_factory=dict)
    # Traits expected among the highest / lowest scores after the questionnaire.
    high_traits: tuple[Trait, ...] = ()
    low_traits: tuple[Trait, ...] = ()
    primary_archetype: Archetype | None = None
    secondary_archetype: Archetype | None = None
    # The top-ranked POI should carry at least one of these feature tags.
    preferred_tags: tuple[str, ...] = ()
    swipes: tuple[SwipeStep, ...] = ()


SOFIA = Persona(
    persona_id="sofia",
    summary="28, Brazilian, first 5-day visit, mid budget, food and art lover, uses the metro.",
    answers=answers((4, 3, 3, 5, 4, 2), (4, 4, 5, 3, 2, 5, 4, 3)),
    high_traits=(Trait.AESTHETIC_SENSITIVITY, Trait.NOVELTY_SEEKING),
    low_traits=(Trait.COMFORT,),
    # Curiosity and aesthetics are equally strong: no label is forced.
    primary_archetype=None,
    preferred_tags=("art_or_architecture", "unusual"),
    swipes=(
        SwipeStep(("art_or_architecture",), SwipeAction.POSITIVE),
        SwipeStep(("unusual", "art_or_architecture"), SwipeAction.POSITIVE),
        SwipeStep(("easy_access",), SwipeAction.PASS),
    ),
)

HIROSHI_AIKO = Persona(
    persona_id="hiroshi_aiko",
    summary="55, Japanese couple, relaxed pace, moderately reduced mobility, cultural sites.",
    answers=answers((2, 1, 5, 4, 2, 5), (2, 2, 5, 1, 5, 2, 2, 5)),
    hard_constraints={"pmr": True},
    high_traits=(Trait.CONTEMPLATION, Trait.COMFORT),
    low_traits=(Trait.SOCIABILITY,),
    primary_archetype=Archetype.RELAXED_WANDERER,
    secondary_archetype=Archetype.CONTEMPLATIVE_AESTHETE,
    preferred_tags=("quiet", "art_or_architecture"),
    swipes=(
        SwipeStep(("quiet", "art_or_architecture"), SwipeAction.POSITIVE),
        SwipeStep(("group_activity",), SwipeAction.NEGATIVE),
    ),
)

FAMILLE_MARTIN = Persona(
    persona_id="famille_martin",
    summary="Family from Lyon (2 adults, 2 children), weekend, kid-friendly, budget, no pork.",
    answers=answers((3, 5, 2, 2, 3, 4), (2, 3, 2, 5, 4, 3, 4, 3)),
    # "no_pork" is not yet supported by the dietary enrichment (halal, kosher, ...).
    hard_constraints={"dietary": ["no_pork"]},
    high_traits=(Trait.SOCIABILITY, Trait.COMFORT),
    low_traits=(Trait.AESTHETIC_SENSITIVITY,),
    primary_archetype=Archetype.SOCIABLE_ADVENTURER,
    preferred_tags=("group_activity",),
    swipes=(
        SwipeStep(("group_activity", "easy_access"), SwipeAction.POSITIVE),
        SwipeStep(("quiet",), SwipeAction.NEGATIVE),
    ),
)

KARIM = Persona(
    persona_id="karim",
    summary="34, British, business trip + 2 free days, off the beaten track, bars and events.",
    answers=answers((5, 5, 1, 3, 3, 1), (5, 4, 2, 5, 1, 3, 4, 1)),
    high_traits=(Trait.EXPLORATION, Trait.SOCIABILITY),
    low_traits=(Trait.CONTEMPLATION, Trait.COMFORT),
    primary_archetype=Archetype.SOCIAL_EXPLORER,
    secondary_archetype=Archetype.CURIOUS_EXPLORER,
    preferred_tags=("less_touristy", "unusual", "group_activity"),
    swipes=(
        SwipeStep(("less_touristy", "unusual"), SwipeAction.POSITIVE),
        SwipeStep(("group_activity",), SwipeAction.POSITIVE),
        SwipeStep(("quiet",), SwipeAction.NEGATIVE),
    ),
)

# Edge personas: profiles that must not get an invented label or score.
NEUTRAL = Persona(
    persona_id="neutral",
    summary="Answers 'neutral' everywhere: known traits, no distinct archetype.",
    answers=answers((3,) * 6, (3,) * 8),
)

ADJECTIVES_ONLY = Persona(
    persona_id="adjectives_only",
    summary="Skips every scenario: all traits known with partial confidence.",
    answers=answers((5, 1, 5, 1, 5, 1), (None,) * 8),
)

SKIPPER = Persona(
    persona_id="skipper",
    summary="Skips the whole questionnaire: no trait may be invented.",
    answers=answers((None,) * 6, (None,) * 8),
)

MAIN_PERSONAS: tuple[Persona, ...] = (SOFIA, HIROSHI_AIKO, FAMILLE_MARTIN, KARIM)
EDGE_PERSONAS: tuple[Persona, ...] = (NEUTRAL, ADJECTIVES_ONLY, SKIPPER)
ALL_PERSONAS: tuple[Persona, ...] = MAIN_PERSONAS + EDGE_PERSONAS
