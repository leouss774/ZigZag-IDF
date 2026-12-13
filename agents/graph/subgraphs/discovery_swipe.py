"""Discovery and swipe-feedback subgraph."""

from langgraph.graph import END, START, StateGraph

from agents.nodes.feedback_learner import create_feedback_learner_node
from agents.nodes.profile_update import apply_profile_updates_node
from shared.state import TripState


def build_discovery_swipe_subgraph(*, base_step: float):
    """Build the swipe-feedback path within the discovery workflow."""
    graph = StateGraph(TripState)
    graph.add_node(
        "feedback_learner",
        create_feedback_learner_node(base_step=base_step),
    )
    graph.add_node("apply_profile_updates", apply_profile_updates_node)
    graph.add_edge(START, "feedback_learner")
    graph.add_edge("feedback_learner", "apply_profile_updates")
    graph.add_edge("apply_profile_updates", END)
    return graph.compile()
