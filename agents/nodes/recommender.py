"""Recommender agent on the plan path: ranks, then tells the Planner its priorities."""

from typing import Any

from agents.nodes.ranking import ranking_node
from shared.messaging import PLANNER, RECOMMENDER, Performative, message, posted


def recommender_node(state: dict[str, Any]) -> dict[str, Any]:
    ranked = ranking_node(state)
    if not ranked:
        return {}
    priorities = {key: round(value, 3) for key, value in ranked["scores_by_id"].items()}
    inform = message(
        state, Performative.INFORM, RECOMMENDER, PLANNER, {"priorities": priorities}
    )
    return {**ranked, "messages": posted(state, inform)}
