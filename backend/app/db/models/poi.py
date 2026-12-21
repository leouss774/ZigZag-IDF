from datetime import UTC, datetime
from typing import Any

from geoalchemy2 import Geometry
from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.db.base import Base


class POIRecord(Base):
    """Persistent Point of Interest stored in PostgreSQL with PostGIS + pgvector."""

    __tablename__ = "pois"
    __table_args__ = (
        UniqueConstraint("source", "source_id", name="uq_pois_source_source_id"),
        Index("ix_pois_category_department", "category", "department"),
    )

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    subcategory: Mapped[str | None] = mapped_column(String(128), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    image_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    geom: Mapped[Any] = mapped_column(
        Geometry(geometry_type="POINT", srid=4326, spatial_index=True),
        nullable=False,
    )

    address: Mapped[str | None] = mapped_column(String(512), nullable=True)
    postal_code: Mapped[str | None] = mapped_column(String(16), nullable=True, index=True)
    city: Mapped[str | None] = mapped_column(String(128), nullable=True)
    department: Mapped[str | None] = mapped_column(String(8), nullable=True, index=True)

    opening_hours_raw: Mapped[str | None] = mapped_column(String(512), nullable=True)
    opening_hours: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    typical_duration_min: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    price_eur: Mapped[float | None] = mapped_column(Float, nullable=True)
    price_tier: Mapped[int | None] = mapped_column(Integer, nullable=True)
    indoor: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    tags: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    dietary_tags: Mapped[dict[str, str]] = mapped_column(JSONB, default=dict, nullable=False)
    accessibility: Mapped[dict[str, bool | None]] = mapped_column(
        JSONB, default=dict, nullable=False
    )
    traits: Mapped[dict[str, float]] = mapped_column(JSONB, default=dict, nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(384), nullable=True)

    source: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    source_id: Mapped[str] = mapped_column(String(255), nullable=False)
    sources_provenance: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    license: Mapped[str | None] = mapped_column(String(128), nullable=True)
    last_verified: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )
