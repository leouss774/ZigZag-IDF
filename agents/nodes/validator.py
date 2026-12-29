"""Agent Critic/Validator vérifiant la faisabilité et les contraintes dures du plan."""

from __future__ import annotations

from datetime import date
from typing import Any

from optimization.constraints import validate_itinerary_steps
from shared.messaging import (
    PLANNER,
    REPLANNER,
    VALIDATOR,
    Performative,
    inbox,
    message,
    posted,
)

# Attempts after which the Validator stops asking for a repair (planning.py).
MAX_PLANNING_RETRIES = 2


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
    rejected = (
        _rejected_poi_ids(state, steps, pois_by_id, hard, weekday_idx) if errors else []
    )
    proposals = inbox(state, VALIDATOR, Performative.PROPOSE)
    proposal = proposals[-1] if proposals else None
    proposer = proposal["sender"] if proposal else PLANNER
    answers = [
        message(
            state,
            Performative.REJECT_PROPOSAL if errors else Performative.ACCEPT_PROPOSAL,
            VALIDATOR,
            proposer,
            {"errors": errors} if errors else {},
            reply_to=proposal,
        )
    ]
    # The conversation is bounded: no more requests once the attempts are used up.
    if errors and retry_count + 1 < MAX_PLANNING_RETRIES:
        answers.append(
            message(
                state,
                Performative.REQUEST,
                VALIDATOR,
                REPLANNER,
                {"action": "repair", "rejected_poi_ids": rejected},
            )
        )
    return {
        "messages": posted(state, *answers),
        "rejected_poi_ids": rejected,
        "validation_errors": errors,
        "is_valid": len(errors) == 0,
        "retry_count": retry_count + (1 if errors else 0),
    }


def _rejected_poi_ids(
    state: dict[str, Any],
    steps: list[dict[str, Any]],
    pois_by_id: dict[str, Any],
    hard: dict[str, Any],
    weekday_idx: int,
) -> list[str]:
    """POIs the replanner should drop so that the next attempt differs from this one.

    A step that breaks a rule on its own is rejected. When only a day total (budget,
    walking) is exceeded, the lowest-priority unlocked step is rejected instead.
    """
    locked = {str(x) for x in (state.get("locked_ids") or [])}
    unlocked = [s for s in steps if str(s.get("poi_id")) not in locked]
    rejected = [
        str(step.get("poi_id"))
        for step in unlocked
        if validate_itinerary_steps(
            [step],
            pois_by_id=pois_by_id,
            dietary_constraints=list(hard.get("dietary") or []),
            require_pmr=bool(hard.get("pmr", False)),
            weekday_idx=weekday_idx,
        )
    ]
    if rejected or not unlocked:
        return rejected
    scores = state.get("scores_by_id") or {}
    weakest = min(unlocked, key=lambda s: scores.get(str(s.get("poi_id")), 1.0))
    return [str(weakest.get("poi_id"))]
