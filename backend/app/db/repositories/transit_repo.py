"""PostGIS and GTFS repository for nearby transit stops and scheduled departures."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from backend.app.db.models.transit import (
    GtfsCalendar,
    GtfsCalendarDate,
    GtfsRoute,
    GtfsStop,
    GtfsStopTime,
    GtfsTrip,
)

WEEKDAY_COLUMNS = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)


def seconds_since_midnight(dt: datetime) -> int:
    """Convert a datetime's wall-clock time to seconds since midnight."""
    return dt.hour * 3600 + dt.minute * 60 + dt.second


def find_nearest_stops(
    session: Session,
    *,
    latitude: float,
    longitude: float,
    radius_m: float = 800.0,
    require_pmr: bool = False,
    limit: int = 8,
) -> list[dict[str, Any]]:
    """Find nearest GTFS stops using PostGIS geography distance."""
    point_geog = text("ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography").bindparams(
        lon=longitude, lat=latitude
    )
    stop_geog = text("gtfs_stops.geom::geography")
    distance_expr = func.ST_Distance(stop_geog, point_geog).label("distance_m")

    stmt = (
        select(GtfsStop, distance_expr)
        .where(func.ST_DWithin(stop_geog, point_geog, radius_m))
        .order_by(distance_expr)
        .limit(limit)
    )
    if require_pmr:
        stmt = stmt.where(GtfsStop.wheelchair_boarding == 1)

    rows = session.execute(stmt).all()
    return [
        {
            "stop_id": stop.stop_id,
            "stop_name": stop.stop_name,
            "latitude": stop.stop_lat,
            "longitude": stop.stop_lon,
            "wheelchair_boarding": stop.wheelchair_boarding,
            "zone_id": stop.zone_id,
            "distance_m": round(float(distance_m), 1),
        }
        for stop, distance_m in rows
    ]


def get_next_departures(
    session: Session,
    *,
    stop_id: str,
    target_date: date,
    after_seconds: int,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Return upcoming scheduled GTFS departures from a stop on a given date."""
    weekday_col = getattr(GtfsCalendar, WEEKDAY_COLUMNS[target_date.weekday()])
    base_services = select(GtfsCalendar.service_id).where(
        weekday_col.is_(True),
        GtfsCalendar.start_date <= target_date,
        GtfsCalendar.end_date >= target_date,
    )
    added_services = select(GtfsCalendarDate.service_id).where(
        GtfsCalendarDate.date == target_date,
        GtfsCalendarDate.exception_type == 1,
    )
    removed_services = select(GtfsCalendarDate.service_id).where(
        GtfsCalendarDate.date == target_date,
        GtfsCalendarDate.exception_type == 2,
    )
    active_services = base_services.union(added_services).except_(removed_services)

    stmt = (
        select(
            GtfsRoute.route_short_name,
            GtfsRoute.route_long_name,
            GtfsRoute.route_type,
            GtfsTrip.trip_id,
            GtfsTrip.trip_headsign,
            GtfsTrip.wheelchair_accessible,
            GtfsStopTime.departure_seconds,
        )
        .join(GtfsTrip, GtfsTrip.trip_id == GtfsStopTime.trip_id)
        .join(GtfsRoute, GtfsRoute.route_id == GtfsTrip.route_id)
        .where(
            GtfsStopTime.stop_id == stop_id,
            GtfsStopTime.departure_seconds >= after_seconds,
            GtfsTrip.service_id.in_(active_services),
        )
        .order_by(GtfsStopTime.departure_seconds)
        .limit(limit)
    )

    rows = session.execute(stmt).all()
    return [
        {
            "route_short_name": row.route_short_name,
            "route_long_name": row.route_long_name,
            "route_type": row.route_type,
            "trip_id": row.trip_id,
            "trip_headsign": row.trip_headsign,
            "wheelchair_accessible": row.wheelchair_accessible == 1,
            "departure_seconds": row.departure_seconds,
        }
        for row in rows
    ]
