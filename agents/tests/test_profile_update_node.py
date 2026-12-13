from datetime import UTC, datetime, timedelta

import pytest

from agents.nodes.profile_update import apply_profile_updates_node
from shared.constants import Archetype, Trait
from shared.schemas.profile import Profile, TraitEstimate


def make_profile() -> Profile:
    created_at = datetime.now(UTC) - timedelta(minutes=1)
    return Profile(
        traits={
            Trait.EXPLORATION: TraitEstimate(score=0.5, confidence=1.0),
            Trait.NOVELTY_SEEKING: TraitEstimate(score=0.5, confidence=1.0),
        },
        created_at=created_at,
        updated_at=created_at,
    )


def test_profile_update_node_applies_valid_updates_and_refreshes_archetypes() -> None:
    profile = make_profile()
    state = {
        "profile": profile.model_dump(mode="json"),
        "profile_updates": {
            "exploration": {"score": 0.9, "confidence": 1.0},
            "novelty_seeking": {"score": 0.8, "confidence": 1.0},
        },
    }

    result = apply_profile_updates_node(state)
    updated_profile = Profile.model_validate(result["profile"])

    assert updated_profile.traits[Trait.EXPLORATION].score == 0.9
    assert updated_profile.primary_archetype is Archetype.CURIOUS_EXPLORER
    assert updated_profile.updated_at > profile.updated_at
    assert result["profile_updates"] == {}
    assert profile.traits[Trait.EXPLORATION].score == 0.5


def test_profile_update_node_does_not_change_timestamp_for_unchanged_scores() -> None:
    profile = make_profile()
    result = apply_profile_updates_node(
        {
            "profile": profile.model_dump(mode="json"),
            "profile_updates": {
                "exploration": {"score": 0.5, "confidence": 1.0},
            },
        }
    )

    assert result == {"profile_updates": {}}


def test_profile_update_node_rejects_updates_for_unknown_traits() -> None:
    profile = make_profile()

    with pytest.raises(ValueError, match="unknown profile trait"):
        apply_profile_updates_node(
            {
                "profile": profile.model_dump(mode="json"),
                "profile_updates": {
                    "comfort": {"score": 0.8, "confidence": 1.0},
                },
            }
        )


def test_profile_update_node_rejects_confidence_changes() -> None:
    profile = make_profile()

    with pytest.raises(ValueError, match="cannot change confidence"):
        apply_profile_updates_node(
            {
                "profile": profile.model_dump(mode="json"),
                "profile_updates": {
                    "exploration": {"score": 0.8, "confidence": 0.9},
                },
            }
        )


def test_profile_update_node_rejects_missing_profile() -> None:
    with pytest.raises(ValueError, match="profile is required"):
        apply_profile_updates_node(
            {"profile_updates": {"exploration": {"score": 0.8, "confidence": 1.0}}}
        )
