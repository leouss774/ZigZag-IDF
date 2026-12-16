"""Derive the factual POI feature tags consumed by profile learning.

The tag vocabulary is owned by ``shared.poi_trait_mapping``; this module only decides,
from source data, which of those tags a POI carries. Rules stay conservative: a tag is
emitted only on an explicit signal, since a wrong tag would move a user's profile.
"""

from __future__ import annotations

from typing import Final

from data.models import NormalizedPOI

LESS_TOURISTY: Final = "less_touristy"
UNUSUAL: Final = "unusual"
GROUP_ACTIVITY: Final = "group_activity"
QUIET: Final = "quiet"
ART_OR_ARCHITECTURE: Final = "art_or_architecture"
SCENIC: Final = "scenic"
EASY_ACCESS: Final = "easy_access"

FEATURE_TAGS: Final[tuple[str, ...]] = (
    LESS_TOURISTY,
    UNUSUAL,
    GROUP_ACTIVITY,
    QUIET,
    ART_OR_ARCHITECTURE,
    SCENIC,
    EASY_ACCESS,
)

_ART_CATEGORIES: Final = frozenset({"museum", "monument"})
_ART_TOURISM: Final = frozenset({"museum", "gallery", "artwork"})
_ART_AMENITY: Final = frozenset({"arts_centre", "place_of_worship"})
_ART_KEYWORDS: Final = ("church", "abbey", "cathedral", "castle", "chateau", "gallery")

_SCENIC_CATEGORIES: Final = frozenset({"viewpoint"})
_SCENIC_LEISURE: Final = frozenset({"garden", "nature_reserve"})
_SCENIC_KEYWORDS: Final = ("viewpoint", "panorama", "garden", "parkandgarden")

_QUIET_LEISURE: Final = frozenset({"garden", "nature_reserve"})
_QUIET_AMENITY: Final = frozenset({"library", "place_of_worship"})

_GROUP_CATEGORIES: Final = frozenset({"bar_nightlife"})
_GROUP_LEISURE: Final = frozenset(
    {"escape_game", "bowling_alley", "amusement_arcade", "water_park", "trampoline_park"}
)
_GROUP_TOURISM: Final = frozenset({"theme_park", "zoo", "aquarium"})
_GROUP_KEYWORDS: Final = ("escape", "bowling", "karaoke", "laser", "themepark")

_UNUSUAL_ARTWORK_TYPES: Final = frozenset({"mural", "graffiti", "installation"})
_UNUSUAL_LEISURE: Final = frozenset({"escape_game"})
_UNUSUAL_KEYWORDS: Final = ("insolite", "unusual", "curiosit", "catacomb", "street_art")

_PARIS_DEPARTMENT: Final = "75"
_TOURIST_HOTSPOT_TOURISM: Final = frozenset({"attraction", "theme_park"})


def _tag(raw_tags: dict[str, object], key: str) -> str:
    return str(raw_tags.get(key, "")).strip().lower()


def _search_text(poi: NormalizedPOI) -> str:
    """Lower-cased name, types and DATAtourisme feature labels, for keyword rules.

    Free-text descriptions are left out: their marketing wording is not factual evidence.
    """
    features = poi.raw_tags.get("datatourisme_features") or []
    labels = features if isinstance(features, list) else [features]
    return " ".join([poi.name, *poi.raw_types, *poi.tags, *map(str, labels)]).lower()


def derive_feature_tags(
    poi: NormalizedPOI,
    *,
    category: str,
    accessibility: dict[str, bool | None],
) -> list[str]:
    """Return the approved feature tags supported by explicit evidence on ``poi``."""
    raw = poi.raw_tags
    tourism, leisure, amenity = _tag(raw, "tourism"), _tag(raw, "leisure"), _tag(raw, "amenity")
    text = _search_text(poi)
    tags: list[str] = []

    if (
        category in _ART_CATEGORIES
        or tourism in _ART_TOURISM
        or amenity in _ART_AMENITY
        or _tag(raw, "historic")
        or any(k in text for k in _ART_KEYWORDS)
    ):
        tags.append(ART_OR_ARCHITECTURE)

    if (
        category in _SCENIC_CATEGORIES
        or tourism == "viewpoint"
        or leisure in _SCENIC_LEISURE
        or _tag(raw, "natural")
        or any(k in text for k in _SCENIC_KEYWORDS)
    ):
        tags.append(SCENIC)

    if leisure in _QUIET_LEISURE or amenity in _QUIET_AMENITY:
        tags.append(QUIET)

    if (
        category in _GROUP_CATEGORIES
        or leisure in _GROUP_LEISURE
        or tourism in _GROUP_TOURISM
        or any(k in text for k in _GROUP_KEYWORDS)
    ):
        tags.append(GROUP_ACTIVITY)

    if (
        _tag(raw, "artwork_type") in _UNUSUAL_ARTWORK_TYPES
        or leisure in _UNUSUAL_LEISURE
        or any(k in text for k in _UNUSUAL_KEYWORDS)
    ):
        tags.append(UNUSUAL)

    # Outer IDF is far less visited than Paris; headline attractions stay excluded.
    if (
        poi.department
        and poi.department != _PARIS_DEPARTMENT
        and tourism not in _TOURIST_HOTSPOT_TOURISM
    ):
        tags.append(LESS_TOURISTY)

    if accessibility.get("pmr") is True:
        tags.append(EASY_ACCESS)

    return tags
