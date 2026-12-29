"""Messages drive behaviour: agents answer, and may refuse."""

from agents.nodes.constraint_guardian import constraint_guardian_node
from agents.nodes.replanner import run_replanner
from agents.nodes.validator import run_validator
from shared.messaging import (
    GUARDIAN,
    REPLANNER,
    TRAVELLER,
    VALIDATOR,
    Performative,
    message,
)


def _said(state: dict, sender: str) -> list[str]:
    return [m["performative"] for m in state["messages"] if m["sender"] == sender]


def test_guardian_refuses_to_lock_a_forbidden_place() -> None:
    state = {
        "trip_config": {"hard_constraints": {"pmr": True}},
        "pois": [{"id": "stairs", "name": "Stairs", "accessibility": {"pmr": False}}],
        "locked_ids": ["stairs"],
    }
    lock = {"action": "lock", "poi_id": "stairs"}
    state["messages"] = [message(state, Performative.REQUEST, TRAVELLER, GUARDIAN, lock)]

    result = constraint_guardian_node(state)

    refusal = result["messages"][1]
    assert refusal["performative"] == Performative.REFUSE
    assert refusal["in_reply_to"] == state["messages"][0]["message_id"]
    assert result["locked_ids"] == []


def test_replanner_refuses_when_only_a_locked_place_could_go() -> None:
    state = {
        "locked_ids": ["a"],
        "pois": [{"id": "a"}],
        "plan_steps": [{"poi_id": "a"}],
    }
    repair = {"action": "repair", "rejected_poi_ids": ["a"]}
    state["messages"] = [message(state, Performative.REQUEST, VALIDATOR, REPLANNER, repair)]

    result = run_replanner(state)

    assert _said(result, REPLANNER) == [Performative.REFUSE]
    assert "plan_steps" not in result


def test_replanner_says_when_it_does_not_understand() -> None:
    result = run_replanner({"live_event": {"type": "strike"}, "pois": []})

    assert _said(result, REPLANNER) == [Performative.NOT_UNDERSTOOD]


def test_validator_rejects_then_asks_for_a_repair() -> None:
    state = {"plan_steps": [{"poi_id": "ghost", "start_min": 600, "end_min": 660}], "pois": []}

    result = run_validator(state)

    assert _said(result, VALIDATOR) == [Performative.REJECT_PROPOSAL, Performative.REQUEST]
