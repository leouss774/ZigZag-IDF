"""Deterministic OR-Tools TOPTW (Team Orienteering Problem with Time Windows) solver."""

from __future__ import annotations

import itertools
from collections.abc import Mapping, Sequence
from typing import Any

from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from optimization.constraints import (
    MEAL_CATEGORIES,
    MEAL_SLOTS,
    check_dietary_and_pmr,
    check_opening_hours,
    meal_slot,
)


def _minutes_to_hhmm(minutes: int) -> str:
    hrs = (minutes // 60) % 24
    mins = minutes % 60
    return f"{hrs:02d}:{mins:02d}"


def solve_daily_toptw(
    *,
    candidates: Sequence[Mapping[str, Any]],
    travel_matrix_min: Sequence[Sequence[int]],
    day_start_min: int = 9 * 60,
    day_end_min: int = 21 * 60,
    weekday_idx: int = 0,
    budget_eur: float | None = None,
    dietary_constraints: Sequence[str] = (),
    require_pmr: bool = False,
    locked_ids: Sequence[str] = (),
    scores_by_id: Mapping[str, float] | None = None,
    time_limit_seconds: int = 3,
) -> list[dict[str, Any]]:
    """Solve a single-day TOPTW itinerary using Google OR-Tools.

    Node 0 in `travel_matrix_min` is the accommodation (start & return depot).
    Nodes 1..N correspond to `candidates[0..N-1]`.
    """
    if not candidates:
        return []
    n_nodes = len(candidates) + 1
    if len(travel_matrix_min) != n_nodes:
        raise ValueError("travel_matrix_min must have len(candidates) + 1 rows")

    locked_set = set(locked_ids)
    eligible_indices: list[int] = []
    for idx, poi in enumerate(candidates, start=1):
        violations = check_dietary_and_pmr(
            poi, dietary_constraints=dietary_constraints, require_pmr=require_pmr
        )
        if not violations:
            eligible_indices.append(idx)

    if not eligible_indices:
        return []

    manager = pywrapcp.RoutingIndexManager(n_nodes, 1, 0)
    routing = pywrapcp.RoutingModel(manager)

    def time_callback(from_index: int, to_index: int) -> int:
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        service = 0
        if from_node > 0:
            service = int(candidates[from_node - 1].get("typical_duration_min", 60))
        return service + int(travel_matrix_min[from_node][to_node])

    transit_cb_idx = routing.RegisterTransitCallback(time_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_cb_idx)

    horizon = day_end_min - day_start_min
    routing.AddDimension(
        transit_cb_idx,
        horizon,  # waiting for a place to open is allowed
        horizon,
        False,
        "Time",
    )
    time_dim = routing.GetDimensionOrDie("Time")
    # Waiting is allowed but costs as much as travelling, so the day has no needless gaps.
    time_dim.SetSlackCostCoefficientForAllVehicles(1)
    time_dim.CumulVar(routing.Start(0)).SetRange(0, 0)
    time_dim.CumulVar(routing.End(0)).SetRange(0, horizon)

    if budget_eur is not None:
        budget_cents = round(budget_eur * 100)

        def cost_callback(from_index: int) -> int:
            node = manager.IndexToNode(from_index)
            if node == 0:
                return 0
            price = candidates[node - 1].get("price_eur")
            return round(float(price) * 100) if price is not None else 0

        cost_cb_idx = routing.RegisterUnaryTransitCallback(cost_callback)
        routing.AddDimensionWithVehicleCapacity(
            cost_cb_idx, 0, [budget_cents], True, "Budget"
        )

    eligible_set = set(eligible_indices)
    for node in range(1, n_nodes):
        index = manager.NodeToIndex(node)
        poi = candidates[node - 1]
        poi_id = str(poi.get("id"))
        duration = int(poi.get("typical_duration_min", 60))

        # Every minute, relative to day start, at which the visit fits the opening hours.
        starts = [
            minute
            for minute in range(horizon - duration + 1)
            if check_opening_hours(
                poi,
                weekday_idx=weekday_idx,
                start_min=day_start_min + minute,
                end_min=day_start_min + minute + duration,
            )
        ]
        if poi.get("category") in MEAL_CATEGORIES:
            starts = [m for m in starts if meal_slot(day_start_min + m) is not None]
        if node not in eligible_set or not starts:
            routing.AddDisjunction([index], 0)
            routing.ActiveVar(index).SetValue(0)
            continue

        window = time_dim.CumulVar(index)
        window.SetRange(starts[0], starts[-1])
        for previous, following in itertools.pairwise(starts):
            if following - previous > 1:
                window.RemoveInterval(previous + 1, following - 1)

        if poi_id in locked_set:
            # High penalty makes dropping a locked POI infeasible unless impossible
            routing.AddDisjunction([index], 1_000_000)
        else:
            raw_score = (scores_by_id or {}).get(poi_id, 1.0)
            penalty = max(100, round(raw_score * 1000))
            routing.AddDisjunction([index], penalty)

    # At most one meal per slot.
    solver = routing.solver()
    meals = [
        manager.NodeToIndex(node)
        for node in range(1, n_nodes)
        if candidates[node - 1].get("category") in MEAL_CATEGORIES
    ]
    for low, high in MEAL_SLOTS.values():
        in_slot = [
            solver.IsBetweenVar(time_dim.CumulVar(i), low - day_start_min, high - day_start_min)
            for i in meals
        ]
        if len(meals) > 1:
            solver.Add(
                solver.Sum(
                    [
                        solver.IsEqualCstVar(routing.ActiveVar(i) + flag, 2)
                        for i, flag in zip(meals, in_slot, strict=True)
                    ]
                )
                <= 1
            )

    search_params = pywrapcp.DefaultRoutingSearchParameters()
    search_params.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    )
    search_params.local_search_metaheuristic = (
        routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    )
    search_params.time_limit.seconds = time_limit_seconds

    solution = routing.SolveWithParameters(search_params)
    if solution is None:
        return []

    steps: list[dict[str, Any]] = []
    index = routing.Start(0)
    prev_node = 0
    while not routing.IsEnd(index):
        node = manager.IndexToNode(index)
        if node > 0:
            poi = candidates[node - 1]
            duration = int(poi.get("typical_duration_min", 60))
            rel_start = solution.Value(time_dim.CumulVar(index))
            abs_start = day_start_min + rel_start
            abs_end = abs_start + duration
            travel_min = int(travel_matrix_min[prev_node][node])
            steps.append(
                {
                    "poi_id": str(poi["id"]),
                    "name": poi.get("name", ""),
                    "category": poi.get("category", "activity"),
                    "start_min": abs_start,
                    "end_min": abs_end,
                    "start_time": _minutes_to_hhmm(abs_start),
                    "end_time": _minutes_to_hhmm(abs_end),
                    "travel_minutes": travel_min,
                    "walking_minutes": travel_min if travel_min <= 15 else 6,
                    "locked": str(poi["id"]) in locked_set,
                }
            )
            prev_node = node
        index = solution.Value(routing.NextVar(index))

    return steps
