"""CLI entrypoint to ingest, deduplicate, enrich, and persist IDF POIs & GTFS."""

from __future__ import annotations

import argparse
import asyncio
import logging
from pathlib import Path

import httpx

from backend.app.db.repositories.poi_repo import upsert_pois
from backend.app.db.session import SessionLocal
from data.enrichment.images import add_images
from data.enrichment.pipeline import enrich_pois
from data.ingestion.datatourisme import DatatourismeClient, load_datatourisme_file
from data.ingestion.deduplicator import deduplicate_pois
from data.ingestion.gtfs import download_gtfs_archive, import_gtfs_zip
from data.ingestion.osm import OsmOverpassClient, load_osm_file
from data.models import IDF_DEPARTMENTS, NormalizedPOI
from data.seeds.loader import load_seed_pois

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


async def _gather_pois(args: argparse.Namespace) -> list[NormalizedPOI]:
    collected: list[NormalizedPOI] = []

    if args.seed:
        seeds = load_seed_pois()
        logger.info("Loaded %d seed POIs", len(seeds))
        collected.extend(seeds)

    if args.datatourisme_file:
        dt_file_pois = load_datatourisme_file(Path(args.datatourisme_file))
        logger.info("Loaded %d POIs from DATAtourisme file", len(dt_file_pois))
        collected.extend(dt_file_pois)

    if args.datatourisme:
        try:
            client = DatatourismeClient()
            dt_pois = await client.fetch_idf_pois(
                departments=tuple(args.departments),
                max_pages_per_department=args.max_pages,
            )
            logger.info("Fetched %d POIs from DATAtourisme API", len(dt_pois))
            collected.extend(dt_pois)
        except (httpx.HTTPError, ValueError, OSError) as exc:
            logger.warning("DATAtourisme ingestion error (continuing): %s", exc)

    if args.osm_file:
        osm_file_pois = load_osm_file(Path(args.osm_file))
        logger.info("Loaded %d POIs from OSM file", len(osm_file_pois))
        collected.extend(osm_file_pois)

    if args.osm:
        try:
            osm_client = OsmOverpassClient()
            osm_pois = await osm_client.fetch_idf_pois(departments=tuple(args.departments))
            logger.info("Fetched %d POIs from Overpass API", len(osm_pois))
            collected.extend(osm_pois)
        except (httpx.HTTPError, ValueError, OSError) as exc:
            logger.warning("OSM ingestion error (continuing): %s", exc)

    return collected


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(description="ZigZag-IDF ingestion & enrichment CLI")
    parser.add_argument("--seed", action="store_true", help="Load curated offline IDF seed POIs")
    parser.add_argument("--datatourisme", action="store_true", help="Fetch from DATAtourisme API")
    parser.add_argument("--datatourisme-file", type=str, help="Load local DATAtourisme JSON/ZIP")
    parser.add_argument("--osm", action="store_true", help="Fetch from OpenStreetMap Overpass API")
    parser.add_argument("--osm-file", type=str, help="Load local Overpass JSON file")
    parser.add_argument("--gtfs-file", type=str, help="Import local IDFM GTFS ZIP archive")
    parser.add_argument(
        "--gtfs-download",
        action="store_true",
        help="Download latest IDFM GTFS ZIP to .cache/idfm_gtfs.zip and import it",
    )
    parser.add_argument(
        "--departments",
        nargs="+",
        default=list(IDF_DEPARTMENTS),
        help="IDF departments to fetch (default: 75 77 78 91 92 93 94 95)",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=2,
        help="Max DATAtourisme pages per department (default: 2)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run parsing, deduplication, and enrichment without writing to PostgreSQL",
    )
    return parser


def main() -> None:
    """Run requested ingestion pipelines."""
    parser = build_parser()
    args = parser.parse_args()

    raw_pois = asyncio.run(_gather_pois(args))
    deduped = deduplicate_pois(raw_pois)
    enriched = enrich_pois(add_images(deduped))
    logger.info(
        "Pipeline summary: raw=%d -> deduped=%d -> enriched=%d",
        len(raw_pois),
        len(deduped),
        len(enriched),
    )

    if args.dry_run:
        return

    with SessionLocal() as session:
        if enriched:
            upserted = upsert_pois(session, enriched)
            logger.info("Upserted %d POIs into PostgreSQL/PostGIS", upserted)
        gtfs_path = Path(args.gtfs_file) if args.gtfs_file else None
        if args.gtfs_download:
            gtfs_path = download_gtfs_archive(Path(".cache/idfm_gtfs.zip"))
            logger.info("Downloaded IDFM GTFS archive to %s", gtfs_path)
        if gtfs_path is not None:
            counts = import_gtfs_zip(session, gtfs_path)
            logger.info("Imported GTFS archive: %s", counts)


if __name__ == "__main__":
    main()
