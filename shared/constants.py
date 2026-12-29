from enum import Enum


class Trait(str, Enum):
    EXPLORATION = "exploration"
    SOCIABILITY = "sociability"
    CONTEMPLATION = "contemplation"
    AESTHETIC_SENSITIVITY = "aesthetic_sensitivity"
    NOVELTY_SEEKING = "novelty_seeking"
    COMFORT = "comfort"


class Archetype(str, Enum):
    CURIOUS_EXPLORER = "curious_explorer"
    CONTEMPLATIVE_AESTHETE = "contemplative_aesthete"
    RELAXED_WANDERER = "relaxed_wanderer"
    SOCIAL_EXPLORER = "social_explorer"
    SOCIABLE_ADVENTURER = "sociable_adventurer"


TRAITS: tuple[str, ...] = tuple(trait.value for trait in Trait)
ARCHETYPES: tuple[str, ...] = tuple(archetype.value for archetype in Archetype)
TIME_SLOTS: tuple[str, ...] = ("morning", "lunch", "afternoon", "evening")

# Street furniture rather than outings: statues, plaques and memorials from OpenStreetMap.
MINOR_SIGHT_TAGS = frozenset({"tourism=artwork", "historic=memorial"})
