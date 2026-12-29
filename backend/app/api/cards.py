"""Swipe deck routes: build a personalized deck and record swipes."""

from collections.abc import Callable
from dataclasses import replace
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from agents.graph.subgraphs.discovery_swipe import build_discovery_swipe_subgraph
from backend.app.api.profile import (
    ProfileResponse,
    StoreDep,
    get_record_or_404,
    profile_response,
    save_or_409,
)
from personalization.learning import DEFAULT_BASE_STEP
from shared.constants import MINOR_SIGHT_TAGS
from shared.schemas.card import Card
from shared.schemas.profile import Profile
from shared.schemas.swipe import SwipeAction, SwipeEvent

router = APIRouter(prefix="/cards", tags=["cards"])

_discovery_swipe = build_discovery_swipe_subgraph(base_step=DEFAULT_BASE_STEP)

PoiDiscovery = Callable[[dict[str, Any]], list[dict[str, Any]]]

# Wide enough that the deck does not run dry once the nearest places are swiped.
DECK_CANDIDATES = 600


def get_poi_discovery() -> PoiDiscovery:
    """Candidate POIs for a trip, hard constraints applied (Dev B's discovery agent)."""
    # Imported lazily: discovery needs the database settings at import time.
    from agents.nodes.poi_discovery import run_poi_discovery
    from agents.tools.mcp_client import make_places_client

    def discover(trip_config: dict[str, Any]) -> list[dict[str, Any]]:
        found = run_poi_discovery(
            {"trip_config": trip_config},
            places_client=make_places_client(),
            limit=DECK_CANDIDATES,
            prefer_images=True,
        )["pois"]
        return [poi for poi in found if MINOR_SIGHT_TAGS.isdisjoint(poi.get("tags") or [])]

    return discover


class DeckRequest(BaseModel):
    profile_id: UUID
    trip_config: dict[str, Any] = Field(default_factory=dict)


class DeckResponse(BaseModel):
    cards: list[Card]


@router.post("/deck", response_model=DeckResponse)
def build_deck(
    request: DeckRequest,
    store: StoreDep,
    discover: Annotated[PoiDiscovery, Depends(get_poi_discovery)],
) -> DeckResponse:
    """Discover, rank and compose the next cards, leaving out POIs already swiped."""
    record = get_record_or_404(store, request.profile_id)
    result = _discovery_swipe.invoke(
        {
            "profile": record.profile.model_dump(mode="json"),
            "questionnaire_baseline": record.questionnaire_baseline,
            "trip_config": request.trip_config,
            "pois": discover(request.trip_config),
            "active_swipe_feedback": record.active_swipe_feedback,
            "passed_poi_ids": sorted(record.passed_poi_ids),
        }
    )
    return DeckResponse(cards=result["cards"])


@router.post("/swipe", response_model=ProfileResponse)
def record_swipe(event: SwipeEvent, store: StoreDep) -> ProfileResponse:
    """Apply a swipe once per ``event_id``; the latest explicit swipe on a POI wins.

    A concurrent change to the same profile returns 409; retrying with the same
    ``event_id`` is then safe.
    """
    record = get_record_or_404(store, event.profile_id)
    if event.event_id in record.processed_event_ids:
        return profile_response(record.profile)

    if event.action is SwipeAction.PASS:
        record = replace(record, passed_poi_ids=record.passed_poi_ids | {event.poi_id})
    else:
        feedback = {
            **record.active_swipe_feedback,
            event.poi_id: {"direction": event.action.value, "poi_tags": event.poi_tags},
        }
        result = _discovery_swipe.invoke(
            {
                "profile": record.profile.model_dump(mode="json"),
                "questionnaire_baseline": record.questionnaire_baseline,
                "active_swipe_feedback": feedback,
            }
        )
        record = replace(
            record,
            profile=Profile.model_validate(result["profile"]),
            active_swipe_feedback=feedback,
            passed_poi_ids=record.passed_poi_ids - {event.poi_id},
        )
    save_or_409(store, record, event)
    return profile_response(record.profile)
