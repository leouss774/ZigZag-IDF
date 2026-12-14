"""Sous-graphe d'assistance en temps réel (Context -> Replanner -> Validator)."""

from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from agents.graph.subgraphs.planning import MAX_PLANNING_RETRIES, PlanningState
from agents.nodes.context import run_context
from agents.nodes.replanner import run_replanner
from agents.nodes.validator import run_validator
from agents.tools.prim_client import PrimClient
from agents.tools.weather_client import WeatherClient


def _route_live_after_validation(state: PlanningState) -> str:
    if state.get("is_valid", False) or int(state.get("retry_count", 0)) >= MAX_PLANNING_RETRIES:
        return END
    return "replanner"


def build_live_subgraph(
    *,
    prim_client: PrimClient | None = None,
    weather_client: WeatherClient | None = None,
    checkpointer: Any | None = None,
) -> Any:
    """Compile the LangGraph Live replanning subgraph for rain, closures, or delays."""

    async def context_node(state: PlanningState) -> dict[str, Any]:
        return await run_context(
            dict(state), weather_client=weather_client, prim_client=prim_client
        )

    def replanner_node(state: PlanningState) -> dict[str, Any]:
        return run_replanner(dict(state))

    def validator_node(state: PlanningState) -> dict[str, Any]:
        return run_validator(dict(state))

    graph = StateGraph(PlanningState)
    graph.add_node("context", context_node)
    graph.add_node("replanner", replanner_node)
    graph.add_node("validator", validator_node)

    graph.add_edge(START, "context")
    graph.add_edge("context", "replanner")
    graph.add_edge("replanner", "validator")
    graph.add_conditional_edges(
        "validator",
        _route_live_after_validation,
        {END: END, "replanner": "replanner"},
    )

    return graph.compile(checkpointer=checkpointer)
