from typing import Final

from shared.constants import Trait

POI_TAG_TRAIT_WEIGHTS: Final[dict[str, dict[Trait, float]]] = {
    "less_touristy": {
        Trait.EXPLORATION: 0.8,
        Trait.NOVELTY_SEEKING: 0.5,
    },
    "unusual": {
        Trait.NOVELTY_SEEKING: 0.9,
        Trait.EXPLORATION: 0.4,
    },
    "group_activity": {
        Trait.SOCIABILITY: 0.9,
    },
    "quiet": {
        Trait.CONTEMPLATION: 0.9,
    },
    "art_or_architecture": {
        Trait.AESTHETIC_SENSITIVITY: 0.9,
    },
    "scenic": {
        Trait.AESTHETIC_SENSITIVITY: 0.9,
    },
    "easy_access": {
        Trait.COMFORT: 0.9,
    },
}
