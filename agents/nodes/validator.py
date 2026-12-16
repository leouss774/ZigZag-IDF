"""Agent Critic/Validator vérifiant la faisabilité et les contraintes dures du plan."""

from __future__ import annotations

from datetime import date
from typing import Any

from optimization.constraints import validate_itinerary_steps


def run_validator(state: dict[str, Any]) -> dict[str, Any]:
    """Validate `plan_steps` against dietary, PMR, opening hours, budget, and locked steps."""
    trip = state.get("trip_config") or {}
    hard = trip.get("hard_constraints") or {}
    steps = list(state.get("plan_steps") or [])
    pois = list(state.get("liked") or state.get("pois") or [])
    pois_by_id = {str(p["id"]): p for p in pois if "id" in p}

    weekday_idx = 0
    if isinstance(trip.get("date"), str):
        try:
            weekday_idx = date.fromisoformat(trip["date"]).weekday()
        except ValueError:
            pass

    errors = validate_itinerary_steps(
        steps,
        pois_by_id=pois_by_id,
        dietary_constraints=list(hard.get("dietary") or []),
        require_pmr=bool(hard.get("pmr", False)),
        budget_eur=trip.get("budget_eur"),
        max_walk_minutes=trip.get("max_walk_minutes"),
        weekday_idx=weekday_idx,
        locked_ids=[str(x) for x in (state.get("locked_ids") or [])],
    )

    retry_count = int(state.get("retry_count", 0))
    return {
        "validation_errors": errors,
        "is_valid": len(errors) == 0,
        "retry_count": retry_count + (1 if errors else 0),
    }
