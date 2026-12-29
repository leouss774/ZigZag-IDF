"""Guardian veto, trip intake, events and meal slots."""

import asyncio

import pytest
from pydantic import ValidationError

from agents.nodes.constraint_guardian import constraint_guardian_node
from agents.nodes.events import run_events
from agents.nodes.replanner import run_replanner
from agents.nodes.trip_intake import trip_intake_node
from optimization.constraints import meal_slot
from optimization.toptw import solve_daily_toptw


def _place(poi_id: str, **extra) -> dict:
    return {"id": poi_id, "name": poi_id, "typical_duration_min": 60, **extra}


def test_guardian_vetoes_rule_breakers_and_dislikes_with_reasons() -> None:
    state = {
        "trip_config": {"budget_eur": 20, "hard_constraints": {"dietary": ["halal"]}},
        "pois": [
            _place("ok", category="restaurant", dietary_tags={"halal": "verified"}),
            _place("unverified", category="restaurant", dietary_tags={"halal": "unknown"}),
            _place("pricey", category="museum", price_eur=30),
            _place("disliked", category="museum"),
        ],
        "active_swipe_feedback": {"disliked": {"direction": "negative", "poi_tags": []}},
    }

    result = constraint_guardian_node(state)

    assert [p["id"] for p in result["pois"]] == ["ok"]
    assert [v["poi_id"] for v in result["vetoed"]] == ["unverified", "pricey", "disliked"]
    assert all(v["reasons"] for v in result["vetoed"])


@pytest.mark.parametrize(
    "trip",
    [
        {"day_start_min": 600, "day_end_min": 500},
        {"hard_constraints": {"dietary": ["no_gluten"]}},
        {"start_latitude": 45.75},
    ],
)
def test_intake_refuses_bad_trips(trip: dict) -> None:
    with pytest.raises(ValidationError):
        trip_intake_node({"trip_config": trip})


def test_events_of_the_day_become_candidates() -> None:
    class Places:
        async def fetch_paris_events(self, **kwargs) -> dict:
            base = {"latitude": 48.857, "longitude": 2.352, "price_type": "gratuit"}
            return {
                "events": [
                    {**base, "id": "on", "title": "Expo", "date_start": "2027-01-01",
                     "date_end": "2027-01-10"},
                    {**base, "id": "over", "title": "Old", "date_start": "2026-01-01",
                     "date_end": "2026-01-02"},
                ]
            }

    result = asyncio.run(
        run_events({"trip_config": {"date": "2027-01-04"}}, places_client=Places())
    )

    assert [(p["id"], p["category"], p["price_eur"]) for p in result["pois"]] == [
        ("on", "event", 0.0)
    ]


def test_a_day_has_at_most_one_lunch_and_one_dinner() -> None:
    meals = [_place(f"r{i}", category="restaurant") for i in range(5)]
    size = len(meals) + 1
    matrix = [[0 if i == j else 5 for j in range(size)] for i in range(size)]

    steps = solve_daily_toptw(candidates=meals, travel_matrix_min=matrix, time_limit_seconds=1)

    assert sorted(meal_slot(s["start_min"]) for s in steps) == ["dinner", "lunch"]


def test_disruption_slows_transit_legs_but_not_walks() -> None:
    result = run_replanner(
        {
            "live_event": {"type": "disruption", "slowdown": 2.0},
            "pois": [_place("a"), _place("b")],
            "travel_matrix_min": [[0, 30, 10], [30, 0, 10], [10, 10, 0]],
        }
    )

    assert result["travel_matrix_min"] == [[0, 60, 10], [60, 0, 10], [10, 10, 0]]


def test_events_follow_their_published_sessions() -> None:
    class Places:
        async def fetch_paris_events(self, **kwargs) -> dict:
            base = {"latitude": 48.857, "longitude": 2.352, "date_start": "2027-01-01",
                    "date_end": "2027-01-31"}
            return {
                "events": [
                    {**base, "id": "today", "title": "Jazz",
                     "occurrences": "2027-01-04T19:00:00+01:00_2027-01-04T20:00:00+01:00"},
                    {**base, "id": "sunday", "title": "Concert",
                     "occurrences": "2027-01-10T11:00:00+01:00_2027-01-10T12:00:00+01:00"},
                ]
            }

    result = asyncio.run(
        run_events({"trip_config": {"date": "2027-01-04"}}, places_client=Places())
    )

    assert [p["id"] for p in result["pois"]] == ["today"]
    assert result["pois"][0]["opening_hours"]["mon"] == [["19:00", "20:00"]]
    assert result["pois"][0]["typical_duration_min"] == 60
