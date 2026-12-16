from typing import Any

import pytest

from data.enrichment.feature_tags import FEATURE_TAGS, derive_feature_tags
from data.enrichment.pipeline import enrich_poi
from data.models import NormalizedPOI
from data.seeds.loader import load_seed_pois
from shared.poi_trait_mapping import POI_TAG_TRAIT_WEIGHTS


def _poi(
    *,
    raw_tags: dict[str, Any] | None = None,
    raw_types: list[str] | None = None,
    department: str | None = "75",
) -> NormalizedPOI:
    return NormalizedPOI(
        id="test:poi",
        name="Test POI",
        latitude=48.85,
        longitude=2.35,
        source="test",
        source_id="poi",
        raw_tags=raw_tags or {},
        raw_types=raw_types or [],
        department=department,
    )


def _derive(poi: NormalizedPOI, category: str = "activity", pmr: bool | None = None) -> list[str]:
    return derive_feature_tags(poi, category=category, accessibility={"pmr": pmr})


def test_derived_vocabulary_matches_shared_mapping() -> None:
    assert set(FEATURE_TAGS) == set(POI_TAG_TRAIT_WEIGHTS)


@pytest.mark.parametrize(
    ("poi", "category", "expected"),
    [
        (_poi(raw_tags={"tourism": "museum"}), "museum", "art_or_architecture"),
        (_poi(raw_tags={"historic": "castle"}), "monument", "art_or_architecture"),
        (_poi(raw_tags={"tourism": "viewpoint"}), "viewpoint", "scenic"),
        (_poi(raw_tags={"leisure": "garden"}), "park_garden", "scenic"),
        (_poi(raw_tags={"leisure": "garden"}), "park_garden", "quiet"),
        (_poi(raw_tags={"amenity": "library"}), "activity", "quiet"),
        (_poi(raw_tags={"amenity": "bar"}), "bar_nightlife", "group_activity"),
        (_poi(raw_tags={"leisure": "escape_game"}), "activity", "group_activity"),
        (_poi(raw_tags={"leisure": "escape_game"}), "activity", "unusual"),
        (_poi(raw_tags={"artwork_type": "mural"}), "activity", "unusual"),
        (_poi(raw_types=["Lieu insolite"]), "activity", "unusual"),
        (_poi(department="93"), "activity", "less_touristy"),
    ],
)
def test_explicit_signal_emits_tag(poi: NormalizedPOI, category: str, expected: str) -> None:
    assert expected in _derive(poi, category)


def test_easy_access_requires_verified_pmr() -> None:
    assert "easy_access" in _derive(_poi(), pmr=True)
    assert "easy_access" not in _derive(_poi(), pmr=None)
    assert "easy_access" not in _derive(_poi(), pmr=False)


def test_less_touristy_excludes_paris_and_headline_attractions() -> None:
    assert "less_touristy" not in _derive(_poi(department="75"))
    assert "less_touristy" not in _derive(_poi(department=None))
    assert "less_touristy" not in _derive(_poi(raw_tags={"tourism": "attraction"}, department="78"))


def test_no_signal_emits_no_tag() -> None:
    assert _derive(_poi(raw_tags={"amenity": "restaurant"}), "restaurant") == []


def test_every_mapped_tag_is_reachable_from_seed_data() -> None:
    produced = {tag for poi in load_seed_pois() for tag in enrich_poi(poi).tags}
    missing = set(POI_TAG_TRAIT_WEIGHTS) - produced
    assert not missing, f"Seed data never yields mapped tags: {sorted(missing)}"
