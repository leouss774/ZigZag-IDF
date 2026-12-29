"""Constraint Guardian agent: vetoes places that break a hard rule, before ranking.

Simple reflex agent: the current place and the trip rules are enough to decide. Its
task is one of maintenance (no forbidden place ever gets through), so preferences and
scores never override it.
"""

from typing import Any

from optimization.constraints import check_dietary_and_pmr
from shared.messaging import (
    GUARDIAN,
    PLANNER,
    RECOMMENDER,
    TRAVELLER,
    Performative,
    inbox,
    message,
    posted,
)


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
    # The traveller's lock requests are answered one by one: a rule outranks a wish.
    requests = {
        m["content"].get("poi_id"): m
        for m in inbox(state, GUARDIAN, Performative.REQUEST)
        if m["content"].get("action") == "lock"
    }
    refused = {v["poi_id"]: v["reasons"] for v in vetoed if v["poi_id"] in locked}
    # A place that is not a candidate cannot be checked, so it cannot be promised.
    known = {str(p.get("id")) for p in pois}
    refused |= {x: ["not among the places found for these rules"] for x in locked - known}
    replies = [
        message(
            state,
            Performative.REFUSE if poi_id in refused else Performative.AGREE,
            GUARDIAN,
            TRAVELLER,
            {"poi_id": poi_id, **({"reasons": refused[poi_id]} if poi_id in refused else {})},
            reply_to=requests.get(poi_id),
        )
        for poi_id in state.get("locked_ids") or []
    ]
    report = message(
        state,
        Performative.INFORM,
        GUARDIAN,
        RECOMMENDER if state.get("profile") else PLANNER,
        {"accepted": len(accepted), "vetoed": [v["poi_id"] for v in vetoed]},
    )
    return {
        "pois": accepted,
        "vetoed": vetoed,
        "locked_ids": [x for x in state.get("locked_ids") or [] if str(x) not in refused],
        "messages": posted(state, *replies, report),
    }
