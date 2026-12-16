"""User onboarding subgraph: questionnaire answers to an up-to-date profile."""

from langgraph.graph import END, START, StateGraph

from agents.nodes.feedback_learner import create_feedback_learner_node
from agents.nodes.profile_update import apply_profile_updates_node
from agents.nodes.profiler import profiler_node
from shared.state import TripState


def _route_after_start(state: TripState) -> str:
    return "profiler" if state.get("questionnaire_answers") is not None else END


def build_onboarding_subgraph(*, base_step: float):
    """Build the profile path: profiler, then replay of active swipes on the new baseline."""
    graph = StateGraph(TripState)
    graph.add_node("profiler", profiler_node)
    # A retake resets traits to the questionnaire baseline; replaying the active
    # swipe feedback restores their effect instead of silently dropping it.
    graph.add_node("feedback_learner", create_feedback_learner_node(base_step=base_step))
    graph.add_node("apply_profile_updates", apply_profile_updates_node)
    graph.add_conditional_edges(START, _route_after_start, ["profiler", END])
    graph.add_edge("profiler", "feedback_learner")
    graph.add_edge("feedback_learner", "apply_profile_updates")
    graph.add_edge("apply_profile_updates", END)
    return graph.compile()
