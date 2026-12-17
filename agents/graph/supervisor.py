"""Supervisor: routes each request to the subgraph that handles its intent."""

from enum import Enum
from typing import Any


class Intent(str, Enum):
    ONBOARDING = "onboarding"  # questionnaire answers -> profile
    DISCOVER = "discover"  # swipe feedback -> updated profile + next deck
    PLAN = "plan"  # POIs + trip -> optimized itinerary
    LIVE = "live"  # disruption -> adapted itinerary


# Main-graph nodes the supervisor can route to.
ROUTE_TARGETS: tuple[str, ...] = ("onboarding", "discovery_swipe", "ranking", "planning", "live")


def route_request(state: dict[str, Any]) -> str:
    """Deterministic routing on the explicit ``intent``; no LLM guesses the user's goal."""
    raw_intent = state.get("intent")
    if raw_intent is None:
        raise ValueError("intent is required to route a request")
    try:
        intent = Intent(raw_intent)
    except ValueError as exc:
        allowed = ", ".join(i.value for i in Intent)
        raise ValueError(f"Unknown intent {raw_intent!r}; expected one of: {allowed}") from exc
    if intent is Intent.ONBOARDING:
        return "onboarding"
    if intent is Intent.DISCOVER:
        return "discovery_swipe"
    if intent is Intent.LIVE:
        return "live"
    # Plan: rank by the profile first when there is one, so the optimizer keeps the
    # user's preferred POIs; otherwise keep the caller's scores.
    return "ranking" if state.get("profile") else "planning"
