"""Tests des contraintes et du solveur TOPTW."""

from __future__ import annotations

from optimization.constraints import validate_itinerary_steps
from optimization.toptw import solve_daily_toptw


def _sample_pois() -> list[dict]:
    return [
        {
            "id": "p1",
            "name": "Musée du Louvre",
            "category": "museum",
            "typical_duration_min": 120,
            "price_eur": 22.0,
            "dietary_tags": {"halal": "unknown"},
            "accessibility": {"pmr": True},
            "opening_hours": {"parsed": True, "mon": [["09:00", "18:00"]]},
        },
        {
            "id": "p2",
            "name": "Bistrot Halal",
            "category": "restaurant",
            "typical_duration_min": 60,
            "price_eur": 25.0,
            "dietary_tags": {"halal": "verified", "no_pork": "verified"},
            "accessibility": {"pmr": True},
            "opening_hours": {"parsed": True, "mon": [["11:30", "22:00"]]},
        },
        {
            "id": "p3",
            "name": "Bar Non-Halal",
            "category": "bar_nightlife",
            "typical_duration_min": 60,
            "price_eur": 15.0,
            "dietary_tags": {"halal": "false"},
            "accessibility": {"pmr": False},
            "opening_hours": {"parsed": True, "mon": [["17:00", "23:00"]]},
        },
    ]


def test_toptw_respects_hard_dietary_pmr_and_locked_steps() -> None:
    pois = _sample_pois()
    matrix = [
        [0, 15, 20, 25],
        [15, 0, 10, 20],
        [20, 10, 0, 15],
        [25, 20, 15, 0],
    ]
    steps = solve_daily_toptw(
        candidates=pois,
        travel_matrix_min=matrix,
        budget_eur=60.0,
        dietary_constraints=["halal"],
        require_pmr=True,
        locked_ids=["p1"],
    )
    selected_ids = [s["poi_id"] for s in steps]
    assert "p1" in selected_ids
    assert "p2" in selected_ids
    assert "p3" not in selected_ids

    pois_by_id = {p["id"]: p for p in pois}
    errors = validate_itinerary_steps(
        steps,
        pois_by_id=pois_by_id,
        dietary_constraints=["halal"],
        require_pmr=True,
        budget_eur=60.0,
        locked_ids=["p1"],
    )
    assert errors == []


def test_validate_catches_budget_and_missing_locked() -> None:
    pois_by_id = {p["id"]: p for p in _sample_pois()}
    bad_steps = [
        {
            "poi_id": "p2",
            "start_min": 600,
            "end_min": 660,
            "travel_minutes": 10,
            "walking_minutes": 10,
        }
    ]
    errors = validate_itinerary_steps(
        bad_steps,
        pois_by_id=pois_by_id,
        budget_eur=10.0,
        locked_ids=["p1"],
    )
    assert any("Budget exceeded" in e for e in errors)
    assert any("Locked POI missing" in e for e in errors)


def test_visits_are_scheduled_inside_split_opening_hours() -> None:
    poi = {
        "id": "late",
        "name": "Ouvre tard",
        "typical_duration_min": 60,
        "opening_hours": {"parsed": True, "mon": [["11:30", "14:00"], ["19:00", "23:00"]]},
    }
    closed = {**poi, "id": "closed", "opening_hours": {"parsed": True, "mon": []}}

    steps = solve_daily_toptw(
        candidates=[poi, closed],
        travel_matrix_min=[[0, 5, 5], [5, 0, 5], [5, 5, 0]],
        weekday_idx=0,
        time_limit_seconds=1,
    )

    assert [s["poi_id"] for s in steps] == ["late"]
    assert 11 * 60 + 30 <= steps[0]["start_min"] <= 13 * 60 or steps[0]["start_min"] >= 19 * 60
