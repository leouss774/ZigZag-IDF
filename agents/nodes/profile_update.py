"""Application-level validation and application of proposed profile updates."""

from datetime import UTC, datetime
from typing import Any

from personalization.archetypes import assign_archetypes
from shared.constants import Trait
from shared.schemas.profile import Profile, TraitEstimate
from shared.state import TripState


def apply_profile_updates_node(state: TripState) -> dict[str, Any]:
    """Validate proposed trait updates and atomically apply accepted changes."""
    raw_updates = state.get("profile_updates", {})
    if not raw_updates:
        return {}

    raw_profile = state.get("profile")
    if raw_profile is None:
        raise ValueError("profile is required when profile updates are present")

    profile = Profile.model_validate(raw_profile)
    updates: dict[Trait, TraitEstimate] = {}
    for trait_id, raw_estimate in raw_updates.items():
        trait = Trait(trait_id)
        current_estimate = profile.traits.get(trait)
        if current_estimate is None:
            raise ValueError(f"Cannot update unknown profile trait: {trait_id}")

        estimate = TraitEstimate.model_validate(raw_estimate)
        if estimate.confidence != current_estimate.confidence:
            raise ValueError(f"Profile update cannot change confidence for trait: {trait_id}")
        updates[trait] = estimate

    updated_traits = {**profile.traits, **updates}
    if updated_traits == profile.traits:
        return {"profile_updates": {}}

    profile_with_updates = profile.model_copy(update={"traits": updated_traits})
    primary, secondary = assign_archetypes(profile_with_updates)
    updated_profile = profile.model_copy(
        update={
            "traits": updated_traits,
            "primary_archetype": primary,
            "secondary_archetype": secondary,
            "updated_at": datetime.now(UTC),
        }
    )

    return {
        "profile": updated_profile.model_dump(mode="json"),
        "profile_updates": {},
    }
