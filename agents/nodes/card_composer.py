"""Card composition agent: turns ranked POIs into a swipe deck, without an LLM."""

from typing import Any

from personalization.cards import DEFAULT_LANGUAGE, compose_card
from shared.schemas.poi import POI
from shared.schemas.profile import Profile
from shared.state import TripState

MAX_CARDS = 10


def card_composer_node(state: TripState) -> dict[str, Any]:
    """Build up to ``MAX_CARDS`` cards from ranked ``pois``, skipping POIs already swiped."""
    raw_pois = state.get("pois") or []
    if not raw_pois:
        return {"cards": []}

    raw_profile = state.get("profile")
    profile = Profile.model_validate(raw_profile) if raw_profile else None
    affinity_by_id = state.get("affinity_by_id") or {}
    already_swiped = set(state.get("active_swipe_feedback") or {}) | set(
        state.get("passed_poi_ids") or []
    )
    language = str((state.get("trip_config") or {}).get("language") or DEFAULT_LANGUAGE)

    cards = []
    for raw in raw_pois:
        poi = POI.model_validate(raw)
        if poi.id in already_swiped:
            continue
        card = compose_card(poi, profile, affinity_by_id.get(poi.id), language)
        cards.append(card.model_dump(mode="json"))
        if len(cards) == MAX_CARDS:
            break
    return {"cards": cards}
