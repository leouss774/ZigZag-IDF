import asyncio

import pytest
from langgraph.graph import END, START, StateGraph

from agents.graph.main_graph import build_main_graph
from agents.graph.subgraphs.planning import PlanningState
from personalization.questionnaire import QUESTIONNAIRE
from shared.constants import Trait
from shared.schemas.profile import Profile, TraitEstimate


def _fake_graph(name: str):
    """Stand-in for Dev B's subgraphs: records what it received, calls no service."""

    def node(state: PlanningState) -> dict:
        return {
            "plan_steps": [{"poi_id": p["id"]} for p in state.get("pois", [])],
            "narrative": name,
            "scores_by_id": state.get("scores_by_id", {}),
        }

    graph = StateGraph(PlanningState)
    graph.add_node(name, node)
    graph.add_edge(START, name)
    graph.add_edge(name, END)
    return graph.compile()


def _raw_poi(poi_id: str, *tags: str) -> dict:
    return {"id": poi_id, "name": poi_id, "latitude": 48.85, "longitude": 2.35, "tags": list(tags)}


@pytest.fixture
def graph():
    return build_main_graph(
        base_step=0.1, planning_graph=_fake_graph("planning"), live_graph=_fake_graph("live")
    )


def run(graph, state: dict) -> dict:
    return asyncio.run(graph.ainvoke(state))


def test_onboarding_intent_builds_a_profile(graph) -> None:
    answers = {question.question_id: 4 for question in QUESTIONNAIRE}

    result = run(graph, {"intent": "onboarding", "questionnaire_answers": answers})

    assert Profile.model_validate(result["profile"]).completion == 1.0
    assert "plan_steps" not in result


def test_discover_intent_returns_a_deck(graph) -> None:
    profile = Profile(traits={Trait.CONTEMPLATION: TraitEstimate(score=0.8, confidence=1.0)})

    result = run(
        graph,
        {
            "intent": "discover",
            "profile": profile.model_dump(mode="json"),
            "pois": [_raw_poi("bar"), _raw_poi("garden", "quiet")],
        },
    )

    assert [card["poi"]["id"] for card in result["cards"]] == ["garden", "bar"]


def test_plan_intent_ranks_by_profile_before_planning(graph) -> None:
    profile = Profile(traits={Trait.CONTEMPLATION: TraitEstimate(score=0.8, confidence=1.0)})

    result = run(
        graph,
        {
            "intent": "plan",
            "profile": profile.model_dump(mode="json"),
            "pois": [_raw_poi("bar"), _raw_poi("garden", "quiet")],
        },
    )

    assert result["narrative"] == "planning"
    assert [step["poi_id"] for step in result["plan_steps"]] == ["garden", "bar"]
    assert result["scores_by_id"] == {"garden": 1.0, "bar": 0.5}


def test_plan_intent_without_profile_keeps_caller_scores(graph) -> None:
    result = run(
        graph,
        {"intent": "plan", "pois": [_raw_poi("a")], "scores_by_id": {"a": 0.3}},
    )

    assert result["scores_by_id"] == {"a": 0.3}


def test_live_intent_goes_to_live_subgraph(graph) -> None:
    result = run(graph, {"intent": "live", "live_event": {"type": "rain"}, "pois": []})

    assert result["narrative"] == "live"


def test_main_graph_builds_with_dev_b_subgraphs() -> None:
    assert build_main_graph() is not None
