"""Agent d'appel au solveur déterministe OR-Tools TOPTW."""

from __future__ import annotations

from datetime import date
from typing import Any

from optimization.toptw import solve_daily_toptw


def _resolve_weekday(trip: dict[str, Any]) -> int:
    raw_date = trip.get("date")
    if isinstance(raw_date, str):
        try:
            return date.fromisoformat(raw_date).weekday()
        except ValueError:
            pass
    return 0


def run_optimizer(state: dict[str, Any]) -> dict[str, Any]:
    """Build an optimal daily itinerary from liked/candidate POIs using OR-Tools."""
    trip = state.get("trip_config") or {}
    context = state.get("context") or {}
    hard = trip.get("hard_constraints") or {}

    pois = list(state.get("liked") or state.get("pois") or [])
    if not pois:
        return {"plan_steps": []}

    locked_ids = [str(x) for x in (state.get("locked_ids") or [])]
    excluded_ids = {str(x) for x in (state.get("excluded_poi_ids") or [])}
    is_rainy = bool(context.get("is_rainy", False))

    filtered_pois: list[dict[str, Any]] = []
    for p in pois:
        pid = str(p.get("id"))
        if pid in excluded_ids and pid not in locked_ids:
            continue
        if is_rainy and p.get("indoor") is False and pid not in locked_ids:
            continue
        filtered_pois.append(p)

    if not filtered_pois:
        # Nothing indoors: relax the rain filter only, never the exclusions.
        filtered_pois = [
            p for p in pois if str(p.get("id")) not in excluded_ids or str(p.get("id")) in locked_ids
        ]

    # Build/slice travel matrix matching filtered_pois
    full_matrix = state.get("travel_matrix_min")
    if isinstance(full_matrix, list) and len(full_matrix) == len(pois) + 1:
        idx_map = {str(p["id"]): i + 1 for i, p in enumerate(pois)}
        keep_indices = [0] + [idx_map[str(p["id"])] for p in filtered_pois if str(p["id"]) in idx_map]
        matrix = [[full_matrix[r][c] for c in keep_indices] for r in keep_indices]
    else:
        n = len(filtered_pois) + 1
        matrix = [[0 if i == j else 15 for j in range(n)] for i in range(n)]

    steps = solve_daily_toptw(
        candidates=filtered_pois,
        travel_matrix_min=matrix,
        day_start_min=int(trip.get("day_start_min", 9 * 60)),
        day_end_min=int(trip.get("day_end_min", 21 * 60)),
        weekday_idx=_resolve_weekday(trip),
        budget_eur=trip.get("budget_eur"),
        dietary_constraints=list(hard.get("dietary") or []),
        require_pmr=bool(hard.get("pmr", False)),
        locked_ids=locked_ids,
        scores_by_id=state.get("scores_by_id"),
    )
    return {"plan_steps": steps}
