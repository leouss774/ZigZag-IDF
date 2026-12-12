"""Normalized opening hours parser for OSM strings and DATAtourisme specs."""

from __future__ import annotations

import re
from typing import Any

DAY_KEYS: tuple[str, ...] = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")

_OSM_DAY_INDEX: dict[str, int] = {
    "mo": 0,
    "tu": 1,
    "we": 2,
    "th": 3,
    "fr": 4,
    "sa": 5,
    "su": 6,
}

_SCHEMA_DAY_INDEX: dict[str, int] = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}

_TIME_RANGE_RE = re.compile(r"(\d{1,2}:\d{2})\s*-\s*(\d{1,2}:\d{2})")
_DAY_TOKEN_RE = re.compile(
    r"\b(Mo|Tu|We|Th|Fr|Sa|Su)(?:\s*-\s*(Mo|Tu|We|Th|Fr|Sa|Su))?\b", re.IGNORECASE
)


def _empty_schedule(*, parsed: bool = False, is_24_7: bool = False) -> dict[str, Any]:
    data: dict[str, Any] = {day: [] for day in DAY_KEYS}
    data["is_24_7"] = is_24_7
    data["parsed"] = parsed
    return data


def _hhmm_to_minutes(value: str) -> int | None:
    parts = value.strip().split(":")
    if len(parts) < 2:
        return None
    try:
        hours = int(parts[0])
        minutes = int(parts[1])
    except ValueError:
        return None
    if not (0 <= hours <= 29 and 0 <= minutes < 60):
        return None
    return hours * 60 + minutes


def _normalize_hhmm(value: str) -> str | None:
    mins = _hhmm_to_minutes(value)
    if mins is None:
        return None
    return f"{mins // 60:02d}:{mins % 60:02d}"


def _expand_osm_days(prefix: str) -> list[int]:
    days: list[int] = []
    for start_tok, end_tok in _DAY_TOKEN_RE.findall(prefix):
        start_idx = _OSM_DAY_INDEX[start_tok.lower()]
        if end_tok:
            end_idx = _OSM_DAY_INDEX[end_tok.lower()]
            if start_idx <= end_idx:
                days.extend(range(start_idx, end_idx + 1))
            else:
                days.extend(range(start_idx, 7))
                days.extend(range(end_idx + 1))
        else:
            days.append(start_idx)
    return days


def parse_osm_opening_hours(raw: str | None) -> dict[str, Any]:
    """Parse common OSM opening_hours expressions into daily [open, close] windows."""
    if not raw or not raw.strip():
        return _empty_schedule(parsed=False)

    cleaned = raw.strip()
    if cleaned.lower() in {"24/7", "24h/24"}:
        schedule = _empty_schedule(parsed=True, is_24_7=True)
        for day in DAY_KEYS:
            schedule[day] = [["00:00", "24:00"]]
        return schedule

    schedule = _empty_schedule(parsed=False)
    any_parsed = False

    for rule in cleaned.split(";"):
        part = rule.strip()
        if not part:
            continue
        ranges = _TIME_RANGE_RE.findall(part)
        if not ranges:
            continue

        first_range_match = _TIME_RANGE_RE.search(part)
        prefix = part[: first_range_match.start()].strip() if first_range_match else ""
        day_indices = _expand_osm_days(prefix) if prefix else list(range(7))
        if not day_indices and prefix and "ph" in prefix.lower():
            continue
        if not day_indices:
            day_indices = list(range(7))

        normalized_windows: list[list[str]] = []
        for open_str, close_str in ranges:
            norm_open = _normalize_hhmm(open_str)
            norm_close = _normalize_hhmm(close_str)
            if norm_open and norm_close:
                normalized_windows.append([norm_open, norm_close])

        if not normalized_windows:
            continue
        any_parsed = True
        for idx in day_indices:
            day_key = DAY_KEYS[idx]
            for win in normalized_windows:
                if win not in schedule[day_key]:
                    schedule[day_key].append(win)

    schedule["parsed"] = any_parsed
    return schedule


def normalize_opening_hours(
    opening_hours_raw: str | None,
    existing: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Normalize OSM or DATAtourisme opening hours into a unified weekly schedule."""
    if opening_hours_raw:
        parsed = parse_osm_opening_hours(opening_hours_raw)
        if parsed["parsed"]:
            return parsed

    if isinstance(existing, dict) and isinstance(existing.get("windows"), list):
        schedule = _empty_schedule(parsed=False)
        any_parsed = False
        for win in existing["windows"]:
            if not isinstance(win, dict):
                continue
            norm_open = _normalize_hhmm(str(win.get("opens") or ""))
            norm_close = _normalize_hhmm(str(win.get("closes") or ""))
            if not (norm_open and norm_close):
                continue
            raw_days = win.get("days") or []
            day_indices: list[int] = []
            for d in raw_days:
                token = str(d).rsplit("/", 1)[-1].rsplit(":", 1)[-1].strip().lower()
                if token in _SCHEMA_DAY_INDEX:
                    day_indices.append(_SCHEMA_DAY_INDEX[token])
            if not day_indices:
                day_indices = list(range(7))
            any_parsed = True
            for idx in day_indices:
                pair = [norm_open, norm_close]
                if pair not in schedule[DAY_KEYS[idx]]:
                    schedule[DAY_KEYS[idx]].append(pair)
        schedule["parsed"] = any_parsed
        if any_parsed:
            return schedule

    if isinstance(existing, dict) and existing.get("parsed") is True:
        return existing
    return _empty_schedule(parsed=False)


def is_open_during_window(
    opening_hours: dict[str, Any] | None,
    weekday_idx: int,
    start_minute: int,
    end_minute: int,
) -> bool | None:
    """Check if a POI is open during [start_minute, end_minute]; returns None if unparsed."""
    if not isinstance(opening_hours, dict) or not opening_hours.get("parsed"):
        return None
    if opening_hours.get("is_24_7"):
        return True
    if not (0 <= weekday_idx <= 6):
        raise ValueError(f"weekday_idx must be 0..6, got {weekday_idx}")

    windows = opening_hours.get(DAY_KEYS[weekday_idx], [])
    for win in windows:
        if not isinstance(win, list | tuple) or len(win) != 2:
            continue
        open_min = _hhmm_to_minutes(str(win[0]))
        close_min = _hhmm_to_minutes(str(win[1]))
        if open_min is None or close_min is None:
            continue
        if close_min < open_min:
            close_min += 24 * 60
        if open_min <= start_minute and end_minute <= close_min:
            return True
    return False

