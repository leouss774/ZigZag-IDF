import pytest

from agents.graph.supervisor import route_request


@pytest.mark.parametrize(
    ("state", "target"),
    [
        ({"intent": "onboarding"}, "onboarding"),
        ({"intent": "discover"}, "discovery_swipe"),
        ({"intent": "live"}, "live"),
        ({"intent": "plan", "profile": {"profile_id": "x"}}, "ranking"),
        ({"intent": "plan"}, "planning"),
    ],
)
def test_routes_each_intent(state: dict, target: str) -> None:
    assert route_request(state) == target


@pytest.mark.parametrize("state", [{}, {"intent": "chat"}])
def test_missing_or_unknown_intent_is_rejected(state: dict) -> None:
    with pytest.raises(ValueError, match="intent"):
        route_request(state)
