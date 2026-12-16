"""Initial PostGIS/pgvector schema for POIs and GTFS transit.

Revision ID: 0001_initial_postgis_poi_gtfs
Revises:
Create Date: 2026-12-12
"""

from collections.abc import Sequence

import geoalchemy2
import pgvector.sqlalchemy
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_postgis_poi_gtfs"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "pois",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("subcategory", sa.String(length=128), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column(
            "geom",
            geoalchemy2.types.Geometry(
                geometry_type="POINT", srid=4326, from_text="ST_GeomFromEWKT", name="geometry"
            ),
            nullable=False,
        ),
        sa.Column("address", sa.String(length=512), nullable=True),
        sa.Column("postal_code", sa.String(length=16), nullable=True),
        sa.Column("city", sa.String(length=128), nullable=True),
        sa.Column("department", sa.String(length=8), nullable=True),
        sa.Column("opening_hours_raw", sa.String(length=512), nullable=True),
        sa.Column("opening_hours", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("typical_duration_min", sa.Integer(), nullable=False),
        sa.Column("price_eur", sa.Float(), nullable=True),
        sa.Column("price_tier", sa.Integer(), nullable=True),
        sa.Column("indoor", sa.Boolean(), nullable=True),
        sa.Column("tags", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("dietary_tags", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("accessibility", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("traits", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("embedding", pgvector.sqlalchemy.vector.VECTOR(dim=384), nullable=True),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("source_id", sa.String(length=255), nullable=False),
        sa.Column("sources_provenance", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("license", sa.String(length=128), nullable=True),
        sa.Column("last_verified", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pois")),
        sa.UniqueConstraint("source", "source_id", name="uq_pois_source_source_id"),
    )
    op.create_index("ix_pois_category", "pois", ["category"])
    op.create_index("ix_pois_department", "pois", ["department"])
    op.create_index("ix_pois_name", "pois", ["name"])
    op.create_index("ix_pois_postal_code", "pois", ["postal_code"])
    op.create_index("ix_pois_source", "pois", ["source"])
    op.create_index("ix_pois_category_department", "pois", ["category", "department"])
    op.execute("CREATE INDEX IF NOT EXISTS ix_pois_geom ON pois USING GIST (geom)")

    op.create_table(
        "gtfs_stops",
        sa.Column("stop_id", sa.String(length=128), nullable=False),
        sa.Column("stop_name", sa.String(length=255), nullable=False),
        sa.Column("stop_lat", sa.Float(), nullable=False),
        sa.Column("stop_lon", sa.Float(), nullable=False),
        sa.Column(
            "geom",
            geoalchemy2.types.Geometry(
                geometry_type="POINT", srid=4326, from_text="ST_GeomFromEWKT", name="geometry"
            ),
            nullable=False,
        ),
        sa.Column("location_type", sa.Integer(), nullable=True),
        sa.Column("parent_station", sa.String(length=128), nullable=True),
        sa.Column("wheelchair_boarding", sa.Integer(), nullable=True),
        sa.Column("zone_id", sa.String(length=32), nullable=True),
        sa.Column("last_verified", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("stop_id", name=op.f("pk_gtfs_stops")),
    )
    op.create_index("ix_gtfs_stops_stop_name", "gtfs_stops", ["stop_name"])
    op.create_index("ix_gtfs_stops_parent_station", "gtfs_stops", ["parent_station"])
    op.execute("CREATE INDEX IF NOT EXISTS ix_gtfs_stops_geom ON gtfs_stops USING GIST (geom)")

    op.create_table(
        "gtfs_routes",
        sa.Column("route_id", sa.String(length=128), nullable=False),
        sa.Column("agency_id", sa.String(length=128), nullable=True),
        sa.Column("route_short_name", sa.String(length=64), nullable=False),
        sa.Column("route_long_name", sa.String(length=255), nullable=False),
        sa.Column("route_type", sa.Integer(), nullable=False),
        sa.Column("route_color", sa.String(length=16), nullable=True),
        sa.Column("route_text_color", sa.String(length=16), nullable=True),
        sa.PrimaryKeyConstraint("route_id", name=op.f("pk_gtfs_routes")),
    )
    op.create_index("ix_gtfs_routes_route_short_name", "gtfs_routes", ["route_short_name"])
    op.create_index("ix_gtfs_routes_route_type", "gtfs_routes", ["route_type"])

    op.create_table(
        "gtfs_trips",
        sa.Column("trip_id", sa.String(length=128), nullable=False),
        sa.Column("route_id", sa.String(length=128), nullable=False),
        sa.Column("service_id", sa.String(length=128), nullable=False),
        sa.Column("trip_headsign", sa.String(length=255), nullable=True),
        sa.Column("direction_id", sa.Integer(), nullable=True),
        sa.Column("wheelchair_accessible", sa.Integer(), nullable=True),
        sa.Column("bikes_allowed", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["route_id"], ["gtfs_routes.route_id"], name=op.f("fk_gtfs_trips_route_id_gtfs_routes"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("trip_id", name=op.f("pk_gtfs_trips")),
    )
    op.create_index("ix_gtfs_trips_route_id", "gtfs_trips", ["route_id"])
    op.create_index("ix_gtfs_trips_service_id", "gtfs_trips", ["service_id"])

    op.create_table(
        "gtfs_stop_times",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("trip_id", sa.String(length=128), nullable=False),
        sa.Column("stop_id", sa.String(length=128), nullable=False),
        sa.Column("arrival_seconds", sa.Integer(), nullable=False),
        sa.Column("departure_seconds", sa.Integer(), nullable=False),
        sa.Column("stop_sequence", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["stop_id"], ["gtfs_stops.stop_id"], name=op.f("fk_gtfs_stop_times_stop_id_gtfs_stops"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["trip_id"], ["gtfs_trips.trip_id"], name=op.f("fk_gtfs_stop_times_trip_id_gtfs_trips"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gtfs_stop_times")),
    )
    op.create_index("ix_gtfs_stop_times_stop_dep", "gtfs_stop_times", ["stop_id", "departure_seconds"])
    op.create_index("ix_gtfs_stop_times_trip_seq", "gtfs_stop_times", ["trip_id", "stop_sequence"])

    op.create_table(
        "gtfs_calendar",
        sa.Column("service_id", sa.String(length=128), nullable=False),
        sa.Column("monday", sa.Boolean(), nullable=False),
        sa.Column("tuesday", sa.Boolean(), nullable=False),
        sa.Column("wednesday", sa.Boolean(), nullable=False),
        sa.Column("thursday", sa.Boolean(), nullable=False),
        sa.Column("friday", sa.Boolean(), nullable=False),
        sa.Column("saturday", sa.Boolean(), nullable=False),
        sa.Column("sunday", sa.Boolean(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.PrimaryKeyConstraint("service_id", name=op.f("pk_gtfs_calendar")),
    )

    op.create_table(
        "gtfs_calendar_dates",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("service_id", sa.String(length=128), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("exception_type", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gtfs_calendar_dates")),
    )
    op.create_index("ix_gtfs_calendar_dates_service_date", "gtfs_calendar_dates", ["service_id", "date"])


def downgrade() -> None:
    op.drop_table("gtfs_calendar_dates")
    op.drop_table("gtfs_calendar")
    op.drop_table("gtfs_stop_times")
    op.drop_table("gtfs_trips")
    op.drop_table("gtfs_routes")
    op.drop_table("gtfs_stops")
    op.drop_table("pois")
