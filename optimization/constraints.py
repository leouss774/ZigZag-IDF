"""Deterministic hard-constraint checks for itinerary optimization and validation."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from data.enrichment.opening_hours import is_open_during_window

MEAL_CATEGORIES: frozenset[str] = frozenset({"restaurant", "cafe_bakery"})
# Minutes after midnight at which a meal may start; one meal per slot.
MEAL_SLOTS: dict[str, tuple[int, int]] = {
    "lunch": (11 * 60 + 30, 14 * 60),
    "dinner": (18 * 60 + 30, 21 * 60),
}


def meal_slot(start_min: int) -> str | None:
    """Name of the meal slot a start time falls in, or ``None`` outside meal times."""
    return next((name for name, (low, high) in MEAL_SLOTS.items() if low <= start_min <= high), None)


def check_dietary_and_pmr(
    poi: Mapping[str, Any],
    *,
    dietary_constraints: Sequence[str] = (),
    require_pmr: bool = False,
) -> list[str]:
    """Return a list of violated hard dietary or PMR accessibility constraints."""
    violations: list[str] = []
    if require_pmr:
        acc = poi.get("accessibility") or {}
        if acc.get("pmr") is not True:
            violations.append(f"{poi.get('name', poi.get('id'))}: PMR accessibility not verified")

    if dietary_constraints and poi.get("category") in {"restaurant", "cafe_bakery", "bar_nightlife"}:
        dietary = poi.get("dietary_tags") or {}
        for req in dietary_constraints:
            if dietary.get(req) != "verified":
                violations.append(
                    f"{poi.get('name', poi.get('id'))}: dietary '{req}' not verified"
                )
    return violations


def check_opening_hours(
    poi: Mapping[str, Any],
    *,
    weekday_idx: int,
    start_min: int,
    end_min: int,
) -> bool:
    """Return True if POI is open (or hours unknown), False if explicitly closed."""
    status = is_open_during_window(poi.get("opening_hours"), weekday_idx, start_min, end_min)
    return status is not False


def validate_itinerary_steps(
    steps: Sequence[Mapping[str, Any]],
    *,
    pois_by_id: Mapping[str, Mapping[str, Any]],
    dietary_constraints: Sequence[str] = (),
    require_pmr: bool = False,
    budget_eur: float | None = None,
    max_walk_minutes: int | None = None,
    weekday_idx: int = 0,
    locked_ids: Sequence[str] = (),
) -> list[str]:
    """Validate an ordered list of plan steps against all hard constraints."""
    errors: list[str] = []
    total_cost = 0.0
    total_walk = 0
    prev_end = -1
    seen_ids: set[str] = set()
    used_slots: set[str] = set()

    for step in steps:
        poi_id = str(step.get("poi_id") or "")
        seen_ids.add(poi_id)
        start_min = int(step.get("start_min", 0))
        end_min = int(step.get("end_min", 0))
        travel_min = int(step.get("travel_minutes", 0))
        walk_min = int(step.get("walking_minutes", 0))
        total_walk += walk_min

        if start_min < prev_end + travel_min and prev_end >= 0:
            errors.append(f"Time overlap or insufficient travel before {poi_id}")
        if end_min <= start_min:
            errors.append(f"Invalid duration for {poi_id}: {start_min} >= {end_min}")
        prev_end = end_min

        poi = pois_by_id.get(poi_id)
        if poi is None:
            errors.append(f"Unknown POI in plan: {poi_id}")
            continue

        if poi.get("category") in MEAL_CATEGORIES:
            slot = meal_slot(start_min)
            if slot is None:
                errors.append(f"{poi.get('name', poi_id)} is a meal outside meal times")
            elif slot in used_slots:
                errors.append(f"Second {slot} planned: {poi.get('name', poi_id)}")
            else:
                used_slots.add(slot)

        errors.extend(
            check_dietary_and_pmr(
                poi, dietary_constraints=dietary_constraints, require_pmr=require_pmr
            )
        )
        if not check_opening_hours(
            poi, weekday_idx=weekday_idx, start_min=start_min, end_min=end_min
        ):
            errors.append(f"{poi.get('name', poi_id)} is closed during {start_min}-{end_min}")

        price = poi.get("price_eur")
        if price is not None:
            total_cost += float(price)

    if budget_eur is not None and total_cost > budget_eur:
        errors.append(f"Budget exceeded: {total_cost:.2f} EUR > {budget_eur:.2f} EUR")
    if max_walk_minutes is not None and total_walk > max_walk_minutes:
        errors.append(f"Walking limit exceeded: {total_walk} min > {max_walk_minutes} min")

    for locked_id in locked_ids:
        if locked_id not in seen_ids:
            errors.append(f"Locked POI missing from plan: {locked_id}")

    return errors
