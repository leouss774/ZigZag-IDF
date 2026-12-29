"""Sous-graphe d'assistance en temps réel (Transport -> Context -> Replanner -> Validator)."""

from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from agents.graph.subgraphs.planning import PlanningState
from agents.nodes.context import run_context
from agents.nodes.replanner import run_replanner
from agents.nodes.transport import run_transport
from agents.nodes.validator import MAX_PLANNING_RETRIES, run_validator
from agents.tools.prim_client import PrimClient
from agents.tools.weather_client import WeatherClient
from shared.messaging import (
    REPLANNER,
    TRAVELLER,
    Performative,
    inbox,
    message,
    posted,
)


def _route_live_after_validation(state: PlanningState) -> str:
    if state.get("is_valid", False) or int(state.get("retry_count", 0)) >= MAX_PLANNING_RETRIES:
        return END
    return "replanner"


def _refused(state: PlanningState) -> bool:
    answers = [m for m in state.get("messages") or [] if m["sender"] == REPLANNER]
    return bool(answers) and answers[-1]["performative"] in (
        Performative.REFUSE,
        Performative.NOT_UNDERSTOOD,
    )


def build_live_subgraph(
    *,
    prim_client: PrimClient | None = None,
    weather_client: WeatherClient | None = None,
    checkpointer: Any | None = None,
) -> Any:
    """Compile the LangGraph Live replanning subgraph for rain, closures, or delays."""

    async def transport_node(state: PlanningState) -> dict[str, Any]:
        # Reuse the planned travel times; compute them only when the caller has none.
        matrix = state.get("travel_matrix_min") or []
        if len(matrix) == len(state.get("pois") or []) + 1:
            return {}
        return await run_transport(dict(state), prim_client=prim_client)

    async def context_node(state: PlanningState) -> dict[str, Any]:
        return await run_context(
            dict(state), weather_client=weather_client, prim_client=prim_client
        )

    def replanner_node(state: PlanningState) -> dict[str, Any]:
        return run_replanner(dict(state))

    def validator_node(state: PlanningState) -> dict[str, Any]:
        return run_validator(dict(state))

    def report_node(state: PlanningState) -> dict[str, Any]:
        # Closes the traveller's request: done, or failed to reach a valid day.
        data = dict(state)
        requests = [
            m
            for m in inbox(data, REPLANNER, Performative.REQUEST)
            if m["sender"] == TRAVELLER
        ]
        agreed = [m for m in inbox(data, TRAVELLER, Performative.AGREE) if m["sender"] == REPLANNER]
        if not requests or not agreed:
            return {}
        valid = bool(data.get("is_valid"))
        done = message(
            data,
            Performative.INFORM if valid else Performative.FAILURE,
            REPLANNER,
            TRAVELLER,
            {"done": True} if valid else {"errors": data.get("validation_errors", [])},
            reply_to=requests[-1],
        )
        return {"messages": posted(data, done)}

    graph = StateGraph(PlanningState)
    graph.add_node("report", report_node)
    graph.add_node("transport", transport_node)
    graph.add_node("context", context_node)
    graph.add_node("replanner", replanner_node)
    graph.add_node("validator", validator_node)

    graph.add_edge(START, "transport")
    graph.add_edge("transport", "context")
    graph.add_edge("context", "replanner")
    graph.add_conditional_edges(
        "replanner",
        # A refusal changes nothing, so there is nothing new to validate.
        lambda state: "report" if _refused(state) else "validator",
        ["report", "validator"],
    )
    graph.add_edge("report", END)
    graph.add_conditional_edges(
        "validator",
        _route_live_after_validation,
        {END: "report", "replanner": "replanner"},
    )

    return graph.compile(checkpointer=checkpointer)
