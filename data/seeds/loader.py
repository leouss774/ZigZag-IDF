"""Loader for curated offline Île-de-France seed POIs."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from data.models import NormalizedPOI

DEFAULT_SEED_PATH = Path(__file__).with_name("idf_pois.json")


def load_seed_pois(path: Path | None = None) -> list[NormalizedPOI]:
    """Load local development seed POIs into NormalizedPOI records."""
    target = path or DEFAULT_SEED_PATH
    with target.open("r", encoding="utf-8") as fh:
        rows = json.load(fh)

    now = datetime.now(UTC)
    return [
        NormalizedPOI(
            id=row["id"],
            name=row["name"],
            latitude=float(row["latitude"]),
            longitude=float(row["longitude"]),
            source="seed",
            source_id=row["id"],
            license=row.get("license", "CC0-1.0 (curated dev fixture)"),
            last_verified=now,
            raw_types=list(row.get("raw_types", [])),
            raw_tags=dict(row.get("raw_tags", {})),
            tags=[t.lower() for t in row.get("raw_types", [])],
            description=row.get("description"),
            image_url=row.get("image_url"),
            address=row.get("address"),
            postal_code=row.get("postal_code"),
            city=row.get("city"),
            department=row.get("department"),
            opening_hours_raw=row.get("opening_hours_raw"),
            price_eur=row.get("price_eur"),
            indoor=row.get("indoor"),
            sources_provenance={"seed": row["id"]},
        )
        for row in rows
    ]
