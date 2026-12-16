"""Composition entry point for the main graph."""

from typing import Any

from langgraph.graph import END, START, StateGraph

from agents.graph.subgraphs.discovery_swipe import PoiDiscoveryNode, build_discovery_swipe_subgraph
from agents.graph.subgraphs.onboarding import build_onboarding_subgraph
from agents.graph.subgraphs.planning import PlanningState
from agents.graph.supervisor import ROUTE_TARGETS, route_request
from agents.nodes.ranking import ranking_node
from personalization.learning import DEFAULT_BASE_STEP
from shared.state import TripState


class MainState(TripState, PlanningState, total=False):
    """Union of the profile/swipe state and Dev B's planning state."""

    intent: str


def build_main_graph(
    *,
    base_step: float = DEFAULT_BASE_STEP,
    poi_discovery: PoiDiscoveryNode | None = None,
    planning_graph: Any | None = None,
    live_graph: Any | None = None,
    prim_client: Any | None = None,
    weather_client: Any | None = None,
    llm_client: Any | None = None,
    checkpointer: Any | None = None,
) -> Any:
    """Compile the main graph; invoke it with ``ainvoke`` (planning nodes are async).

    ``planning_graph`` and ``live_graph`` default to Dev B's subgraphs built with the
    given clients; pass prebuilt graphs to inject fakes in tests.
    """
    if planning_graph is None or live_graph is None:
        # Imported lazily: Dev B's subgraphs need OR-Tools and the external clients.
        from agents.graph.subgraphs.live import build_live_subgraph
        from agents.graph.subgraphs.planning import build_planning_subgraph

        planning_graph = planning_graph or build_planning_subgraph(
            prim_client=prim_client, weather_client=weather_client, llm_client=llm_client
        )
        live_graph = live_graph or build_live_subgraph(
            prim_client=prim_client, weather_client=weather_client
        )

    graph = StateGraph(MainState)
    graph.add_node("onboarding", build_onboarding_subgraph(base_step=base_step))
    graph.add_node(
        "discovery_swipe",
        build_discovery_swipe_subgraph(base_step=base_step, poi_discovery=poi_discovery),
    )
    # Personalizes the itinerary: the optimizer keeps higher-ranked POIs first.
    graph.add_node("ranking", ranking_node)
    graph.add_node("planning", planning_graph)
    graph.add_node("live", live_graph)

    graph.add_conditional_edges(START, route_request, list(ROUTE_TARGETS))
    graph.add_edge("ranking", "planning")
    for node in ("onboarding", "discovery_swipe", "planning", "live"):
        graph.add_edge(node, END)
    return graph.compile(checkpointer=checkpointer)
