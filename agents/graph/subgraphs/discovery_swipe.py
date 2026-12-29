"""Discovery and swipe-feedback subgraph."""

from collections.abc import Callable
from typing import Any

from langgraph.graph import END, START, StateGraph

from agents.nodes.card_composer import card_composer_node
from agents.nodes.constraint_guardian import constraint_guardian_node
from agents.nodes.feedback_learner import create_feedback_learner_node
from agents.nodes.profile_update import apply_profile_updates_node
from agents.nodes.ranking import ranking_node
from shared.state import TripState

PoiDiscoveryNode = Callable[[TripState], dict[str, Any]]


def build_discovery_swipe_subgraph(
    *,
    base_step: float,
    poi_discovery: PoiDiscoveryNode | None = None,
):
    """Build the swipe loop: learn from feedback, then rank and compose the next deck.

    The profile is updated before ranking so the next cards reflect the latest swipes.
    ``poi_discovery`` fills ``pois`` (e.g. Dev B's ``run_poi_discovery``); without it,
    the caller supplies ``pois`` in the state.
    """
    graph = StateGraph(TripState)
    graph.add_node("feedback_learner", create_feedback_learner_node(base_step=base_step))
    graph.add_node("apply_profile_updates", apply_profile_updates_node)
    graph.add_node("constraint_guardian", constraint_guardian_node)
    graph.add_node("ranking", ranking_node)
    graph.add_node("card_composer", card_composer_node)

    graph.add_edge(START, "feedback_learner")
    graph.add_edge("feedback_learner", "apply_profile_updates")
    if poi_discovery is not None:
        graph.add_node("poi_discovery", poi_discovery)
        graph.add_edge("apply_profile_updates", "poi_discovery")
        graph.add_edge("poi_discovery", "constraint_guardian")
    else:
        graph.add_edge("apply_profile_updates", "constraint_guardian")
    graph.add_edge("constraint_guardian", "ranking")
    graph.add_edge("ranking", "card_composer")
    graph.add_edge("card_composer", END)
    return graph.compile()
