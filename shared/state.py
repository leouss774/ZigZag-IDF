from typing import Any, Literal, TypedDict


class SwipeFeedbackState(TypedDict):
    direction: Literal["positive", "negative"]
    poi_tags: list[str]


class TripState(TypedDict, total=False):
    profile: dict[str, Any]
    questionnaire_answers: dict[str, int | None]
    questionnaire_baseline: dict[str, dict[str, float]]
    active_swipe_feedback: dict[str, SwipeFeedbackState]
    passed_poi_ids: list[str]
    profile_updates: dict[str, dict[str, float]]
    trip_config: dict[str, Any]
    pois: list[dict[str, Any]]
    vetoed: list[dict[str, Any]]
    locked_ids: list[str]
    conversation_id: str
    affinity_by_id: dict[str, float | None]
    scores_by_id: dict[str, float]
    cards: list[dict[str, Any]]
    plan_steps: list[dict[str, Any]]
    messages: list[dict[str, Any]]
