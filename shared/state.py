from typing import Any, TypedDict


class TripState(TypedDict, total=False):
    profile: dict[str, Any]
    trip_config: dict[str, Any]
    pois: list[dict[str, Any]]
    cards: list[dict[str, Any]]
    plan_steps: list[dict[str, Any]]
    messages: list[dict[str, Any]]
