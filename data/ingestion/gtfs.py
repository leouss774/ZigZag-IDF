"""IDFM GTFS static schedule and stop importer for PostgreSQL/PostGIS."""

from __future__ import annotations

import csv
import io
import zipfile
from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from agents.tools.geo_utils import is_in_idf_bbox
from backend.app.config import settings
from backend.app.db.models.transit import (
    GtfsCalendar,
    GtfsCalendarDate,
    GtfsRoute,
    GtfsStop,
    GtfsStopTime,
    GtfsTrip,
)

GTFS_LICENSE = "Licence Ouverte / Open Licence 2.0 (Île-de-France Mobilités)"


def parse_gtfs_time_seconds(value: str) -> int:
    """Convert GTFS HH:MM:SS (including >=24:00:00) into integer seconds since midnight."""
    parts = value.strip().split(":")
    if len(parts) != 3:
        raise ValueError(f"Invalid GTFS time value: {value!r}")
    hours, minutes, seconds = (int(p) for p in parts)
    return hours * 3600 + minutes * 60 + seconds


def parse_gtfs_date(value: str) -> date:
    """Parse GTFS YYYYMMDD date string."""
    return datetime.strptime(value.strip(), "%Y%m%d").date()


def _parse_optional_int(value: str | None) -> int | None:
    if value is None or value.strip() == "":
        return None
    return int(value)


def _iter_csv_rows(zf: zipfile.ZipFile, filename: str) -> Iterator[dict[str, str]]:
    if filename not in zf.namelist():
        return
    with zf.open(filename, "r") as raw:
        text_stream = io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")
        reader = csv.DictReader(text_stream)
        yield from reader


def download_gtfs_archive(dest_path: Path, url: str | None = None, timeout: float = 120.0) -> Path:
    """Stream-download the IDFM GTFS ZIP archive to a local file."""
    target_url = url or settings.idfm_gtfs_url
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    with httpx.stream("GET", target_url, timeout=timeout, follow_redirects=True) as resp:
        resp.raise_for_status()
        with dest_path.open("wb") as fh:
            for chunk in resp.iter_bytes(chunk_size=65536):
                fh.write(chunk)
    return dest_path


def parse_gtfs_stops(
    zf: zipfile.ZipFile, *, idf_only: bool = True
) -> list[dict[str, Any]]:
    """Parse stops.txt rows, optionally filtering to the Île-de-France bounding box."""
    now = datetime.now(UTC)
    stops: list[dict[str, Any]] = []
    for row in _iter_csv_rows(zf, "stops.txt"):
        try:
            lat = float(row["stop_lat"])
            lon = float(row["stop_lon"])
        except (KeyError, TypeError, ValueError):
            continue
        if idf_only and not is_in_idf_bbox(lat, lon):
            continue
        stops.append(
            {
                "stop_id": row["stop_id"].strip(),
                "stop_name": row.get("stop_name", "").strip()[:255],
                "stop_lat": lat,
                "stop_lon": lon,
                "location_type": _parse_optional_int(row.get("location_type")),
                "parent_station": (row.get("parent_station") or "").strip() or None,
                "wheelchair_boarding": _parse_optional_int(row.get("wheelchair_boarding")),
                "zone_id": (row.get("zone_id") or "").strip() or None,
                "last_verified": now,
            }
        )
    return stops


def import_gtfs_zip(
    session: Session,
    zip_path: Path,
    *,
    idf_only: bool = True,
    batch_size: int = 2000,
    max_stop_times: int | None = None,
) -> dict[str, int]:
    """Import GTFS stops, routes, trips, calendars, and stop_times into PostgreSQL/PostGIS."""
    counts = {
        "stops": 0,
        "routes": 0,
        "trips": 0,
        "stop_times": 0,
        "calendar": 0,
        "calendar_dates": 0,
    }

    with zipfile.ZipFile(zip_path, "r") as zf:
        stops = parse_gtfs_stops(zf, idf_only=idf_only)
        stop_ids = {s["stop_id"] for s in stops}
        for start in range(0, len(stops), batch_size):
            chunk = [
                {
                    **s,
                    "geom": func.ST_SetSRID(func.ST_MakePoint(s["stop_lon"], s["stop_lat"]), 4326),
                }
                for s in stops[start : start + batch_size]
            ]
            stmt = pg_insert(GtfsStop).values(chunk)
            stmt = stmt.on_conflict_do_update(
                index_elements=["stop_id"],
                set_={
                    "stop_name": stmt.excluded.stop_name,
                    "stop_lat": stmt.excluded.stop_lat,
                    "stop_lon": stmt.excluded.stop_lon,
                    "geom": stmt.excluded.geom,
                    "wheelchair_boarding": stmt.excluded.wheelchair_boarding,
                    "last_verified": stmt.excluded.last_verified,
                },
            )
            session.execute(stmt)
        counts["stops"] = len(stops)

        routes = [
            {
                "route_id": row["route_id"].strip(),
                "agency_id": (row.get("agency_id") or "").strip() or None,
                "route_short_name": (row.get("route_short_name") or "")[:64],
                "route_long_name": (row.get("route_long_name") or "")[:255],
                "route_type": int(row["route_type"]),
                "route_color": (row.get("route_color") or "").strip() or None,
                "route_text_color": (row.get("route_text_color") or "").strip() or None,
            }
            for row in _iter_csv_rows(zf, "routes.txt")
            if row.get("route_id")
        ]
        route_ids = {r["route_id"] for r in routes}
        for start in range(0, len(routes), batch_size):
            chunk = routes[start : start + batch_size]
            stmt = pg_insert(GtfsRoute).values(chunk).on_conflict_do_nothing(index_elements=["route_id"])
            session.execute(stmt)
        counts["routes"] = len(routes)

        trips = [
            {
                "trip_id": row["trip_id"].strip(),
                "route_id": row["route_id"].strip(),
                "service_id": row["service_id"].strip(),
                "trip_headsign": (row.get("trip_headsign") or "")[:255] or None,
                "direction_id": _parse_optional_int(row.get("direction_id")),
                "wheelchair_accessible": _parse_optional_int(row.get("wheelchair_accessible")),
                "bikes_allowed": _parse_optional_int(row.get("bikes_allowed")),
            }
            for row in _iter_csv_rows(zf, "trips.txt")
            if row.get("trip_id") and row.get("route_id", "").strip() in route_ids
        ]
        trip_ids = {t["trip_id"] for t in trips}
        for start in range(0, len(trips), batch_size):
            chunk = trips[start : start + batch_size]
            stmt = pg_insert(GtfsTrip).values(chunk).on_conflict_do_nothing(index_elements=["trip_id"])
            session.execute(stmt)
        counts["trips"] = len(trips)

        calendars = [
            {
                "service_id": row["service_id"].strip(),
                "monday": row.get("monday") == "1",
                "tuesday": row.get("tuesday") == "1",
                "wednesday": row.get("wednesday") == "1",
                "thursday": row.get("thursday") == "1",
                "friday": row.get("friday") == "1",
                "saturday": row.get("saturday") == "1",
                "sunday": row.get("sunday") == "1",
                "start_date": parse_gtfs_date(row["start_date"]),
                "end_date": parse_gtfs_date(row["end_date"]),
            }
            for row in _iter_csv_rows(zf, "calendar.txt")
            if row.get("service_id")
        ]
        for start in range(0, len(calendars), batch_size):
            stmt = (
                pg_insert(GtfsCalendar)
                .values(calendars[start : start + batch_size])
                .on_conflict_do_nothing(index_elements=["service_id"])
            )
            session.execute(stmt)
        counts["calendar"] = len(calendars)

        cal_dates = [
            {
                "service_id": row["service_id"].strip(),
                "date": parse_gtfs_date(row["date"]),
                "exception_type": int(row["exception_type"]),
            }
            for row in _iter_csv_rows(zf, "calendar_dates.txt")
            if row.get("service_id") and row.get("date")
        ]
        for start in range(0, len(cal_dates), batch_size):
            session.execute(pg_insert(GtfsCalendarDate).values(cal_dates[start : start + batch_size]))
        counts["calendar_dates"] = len(cal_dates)

        stop_time_batch: list[dict[str, Any]] = []
        for row in _iter_csv_rows(zf, "stop_times.txt"):
            sid = (row.get("stop_id") or "").strip()
            tid = (row.get("trip_id") or "").strip()
            if sid not in stop_ids or tid not in trip_ids:
                continue
            stop_time_batch.append(
                {
                    "trip_id": tid,
                    "stop_id": sid,
                    "arrival_seconds": parse_gtfs_time_seconds(row["arrival_time"]),
                    "departure_seconds": parse_gtfs_time_seconds(row["departure_time"]),
                    "stop_sequence": int(row["stop_sequence"]),
                }
            )
            counts["stop_times"] += 1
            if len(stop_time_batch) >= batch_size:
                session.execute(pg_insert(GtfsStopTime).values(stop_time_batch))
                stop_time_batch.clear()
            if max_stop_times is not None and counts["stop_times"] >= max_stop_times:
                break
        if stop_time_batch:
            session.execute(pg_insert(GtfsStopTime).values(stop_time_batch))

    session.commit()
    return counts
