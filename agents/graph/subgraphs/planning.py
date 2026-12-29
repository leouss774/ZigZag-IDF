"""Sous-graphe de planification (Transport + Context -> Optimizer -> Validator)."""

from __future__ import annotations

from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from agents.llm.client import LLMClient
from agents.nodes.context import run_context
from agents.nodes.narrator import run_narrator
from agents.nodes.optimizer import run_optimizer
from agents.nodes.replanner import run_replanner
from agents.nodes.transport import run_transport
from agents.nodes.validator import run_validator
from agents.tools.prim_client import PrimClient
from agents.tools.weather_client import WeatherClient

MAX_PLANNING_RETRIES = 2


class PlanningState(TypedDict, total=False):
    """Typed state for Planning and Live subgraphs, compatible with shared.state.TripState."""

    profile: dict[str, Any]
    trip_config: dict[str, Any]
    pois: list[dict[str, Any]]
    liked: list[dict[str, Any]]
    locked_ids: list[str]
    excluded_poi_ids: list[str]
    rejected_poi_ids: list[str]
    scores_by_id: dict[str, float]
    events: list[dict[str, Any]]
    context: dict[str, Any]
    travel_matrix_min: list[list[int]]
    plan_steps: list[dict[str, Any]]
    validation_errors: list[str]
    is_valid: bool
    retry_count: int
    live_event: dict[str, Any]
    replan_reason: str
    narrative: str
    errors: list[str]
    messages: list[dict[str, Any]]


def _route_after_validation(state: PlanningState) -> str:
    if state.get("is_valid", False):
        return "narrator"
    if int(state.get("retry_count", 0)) >= MAX_PLANNING_RETRIES:
        return "narrator"
    return "replanner"


def build_planning_subgraph(
    *,
    prim_client: PrimClient | None = None,
    weather_client: WeatherClient | None = None,
    llm_client: LLMClient | None = None,
    checkpointer: Any | None = None,
) -> Any:
    """Compile the LangGraph Planning subgraph with bounded validation retries."""

    async def transport_node(state: PlanningState) -> dict[str, Any]:
        return await run_transport(dict(state), prim_client=prim_client)

    async def context_node(state: PlanningState) -> dict[str, Any]:
        return await run_context(
            dict(state), weather_client=weather_client, prim_client=prim_client
        )

    def optimizer_node(state: PlanningState) -> dict[str, Any]:
        return run_optimizer(dict(state))

    def validator_node(state: PlanningState) -> dict[str, Any]:
        return run_validator(dict(state))

    def replanner_node(state: PlanningState) -> dict[str, Any]:
        return run_replanner(dict(state))

    async def narrator_node(state: PlanningState) -> dict[str, Any]:
        return await run_narrator(dict(state), llm_client=llm_client)

    graph = StateGraph(PlanningState)
    graph.add_node("transport", transport_node)
    graph.add_node("context", context_node)
    graph.add_node("optimizer", optimizer_node)
    graph.add_node("validator", validator_node)
    graph.add_node("replanner", replanner_node)
    graph.add_node("narrator", narrator_node)

    graph.add_edge(START, "transport")
    graph.add_edge("transport", "context")
    graph.add_edge("context", "optimizer")
    graph.add_edge("optimizer", "validator")
    graph.add_conditional_edges(
        "validator",
        _route_after_validation,
        {"narrator": "narrator", "replanner": "replanner"},
    )
    graph.add_edge("replanner", "validator")
    graph.add_edge("narrator", END)

    return graph.compile(checkpointer=checkpointer)
