"""Constraint Guardian agent: vetoes places that break a hard rule, before ranking.

Simple reflex agent: the current place and the trip rules are enough to decide. Its
task is one of maintenance (no forbidden place ever gets through), so preferences and
scores never override it.
"""

from typing import Any

from optimization.constraints import check_dietary_and_pmr


def constraint_guardian_node(state: dict[str, Any]) -> dict[str, Any]:
    """Split ``pois`` into accepted places and ``vetoed`` ones, each with its reasons."""
    pois = state.get("pois") or []
    if not pois:
        return {}
    trip = state.get("trip_config") or {}
    hard = trip.get("hard_constraints") or {}
    budget = trip.get("budget_eur")
    locked = {str(x) for x in (state.get("locked_ids") or [])}
    feedback = state.get("active_swipe_feedback") or {}

    accepted: list[dict[str, Any]] = []
    vetoed: list[dict[str, Any]] = []
    for poi in pois:
        poi_id = str(poi.get("id"))
        reasons = check_dietary_and_pmr(
            poi,
            dietary_constraints=list(hard.get("dietary") or []),
            require_pmr=bool(hard.get("pmr", False)),
        )
        price = poi.get("price_eur")
        if budget is not None and price is not None and float(price) > budget:
            reasons.append(f"{poi.get('name', poi_id)}: costs more than the day budget")
        # A swipe is a preference, not a rule: locking the place overrides it.
        if poi_id not in locked and (feedback.get(poi_id) or {}).get("direction") == "negative":
            reasons.append(f"{poi.get('name', poi_id)}: disliked by the traveller")
        if reasons:
            vetoed.append({"poi_id": poi_id, "name": poi.get("name"), "reasons": reasons})
        else:
            accepted.append(poi)
    return {"pois": accepted, "vetoed": vetoed}
