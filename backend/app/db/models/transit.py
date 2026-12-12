from datetime import UTC, date, datetime
from typing import Any

from geoalchemy2 import Geometry
from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.db.base import Base


class GtfsStop(Base):
    """IDFM GTFS stop / station with PostGIS location and accessibility."""

    __tablename__ = "gtfs_stops"

    stop_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    stop_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    stop_lat: Mapped[float] = mapped_column(Float, nullable=False)
    stop_lon: Mapped[float] = mapped_column(Float, nullable=False)
    geom: Mapped[Any] = mapped_column(
        Geometry(geometry_type="POINT", srid=4326, spatial_index=True),
        nullable=False,
    )
    location_type: Mapped[int | None] = mapped_column(Integer, nullable=True)
    parent_station: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    wheelchair_boarding: Mapped[int | None] = mapped_column(Integer, nullable=True)
    zone_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    last_verified: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )


class GtfsRoute(Base):
    """IDFM GTFS transit route (Metro, RER, Transilien, Tram, Bus)."""

    __tablename__ = "gtfs_routes"

    route_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    agency_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    route_short_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    route_long_name: Mapped[str] = mapped_column(String(255), nullable=False)
    route_type: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    route_color: Mapped[str | None] = mapped_column(String(16), nullable=True)
    route_text_color: Mapped[str | None] = mapped_column(String(16), nullable=True)


class GtfsTrip(Base):
    """IDFM GTFS scheduled trip."""

    __tablename__ = "gtfs_trips"

    trip_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    route_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("gtfs_routes.route_id", ondelete="CASCADE"), index=True
    )
    service_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    trip_headsign: Mapped[str | None] = mapped_column(String(255), nullable=True)
    direction_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    wheelchair_accessible: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bikes_allowed: Mapped[int | None] = mapped_column(Integer, nullable=True)


class GtfsStopTime(Base):
    """IDFM GTFS stop arrival/departure time stored as seconds since service midnight."""

    __tablename__ = "gtfs_stop_times"
    __table_args__ = (
        Index("ix_gtfs_stop_times_stop_dep", "stop_id", "departure_seconds"),
        Index("ix_gtfs_stop_times_trip_seq", "trip_id", "stop_sequence"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trip_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("gtfs_trips.trip_id", ondelete="CASCADE"), nullable=False
    )
    stop_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("gtfs_stops.stop_id", ondelete="CASCADE"), nullable=False
    )
    arrival_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    departure_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    stop_sequence: Mapped[int] = mapped_column(Integer, nullable=False)


class GtfsCalendar(Base):
    """IDFM GTFS weekly service schedule."""

    __tablename__ = "gtfs_calendar"

    service_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    monday: Mapped[bool] = mapped_column(Boolean, nullable=False)
    tuesday: Mapped[bool] = mapped_column(Boolean, nullable=False)
    wednesday: Mapped[bool] = mapped_column(Boolean, nullable=False)
    thursday: Mapped[bool] = mapped_column(Boolean, nullable=False)
    friday: Mapped[bool] = mapped_column(Boolean, nullable=False)
    saturday: Mapped[bool] = mapped_column(Boolean, nullable=False)
    sunday: Mapped[bool] = mapped_column(Boolean, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)


class GtfsCalendarDate(Base):
    """IDFM GTFS service date exceptions (holidays, special runs)."""

    __tablename__ = "gtfs_calendar_dates"
    __table_args__ = (Index("ix_gtfs_calendar_dates_service_date", "service_id", "date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    service_id: Mapped[str] = mapped_column(String(128), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    exception_type: Mapped[int] = mapped_column(Integer, nullable=False)
