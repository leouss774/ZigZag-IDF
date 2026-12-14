from __future__ import annotations

import io
import zipfile
from datetime import UTC, datetime

import httpx
import pytest

from data.enrichment.embeddings import EMBEDDING_DIM, compute_text_embedding
from data.enrichment.opening_hours import is_open_during_window, normalize_opening_hours
from data.enrichment.pipeline import enrich_poi, enrich_pois
from data.ingestion.datatourisme import DatatourismeClient, parse_datatourisme_item
from data.ingestion.deduplicator import deduplicate_pois
from data.ingestion.gtfs import parse_gtfs_stops, parse_gtfs_time_seconds
from data.ingestion.osm import OsmOverpassClient, parse_osm_element
from data.models import IDF_DEPARTMENTS, TRAIT_AXES, NormalizedPOI
from data.seeds.loader import load_seed_pois


def test_seed_pois_cover_all_idf_departments_and_enrich() -> None:
    seeds = load_seed_pois()
    assert len(seeds) >= 8
    departments = {poi.department for poi in seeds}
    assert set(IDF_DEPARTMENTS).issubset(departments)

    enriched = enrich_pois(seeds)
    for item in enriched:
        assert set(item.traits.keys()) == set(TRAIT_AXES)
        assert all(0.0 <= val <= 1.0 for val in item.traits.values())
        shared = item.to_shared_poi()
        assert shared.id == item.id
        assert item.category in shared.tags


def test_parse_datatourisme_item_extracts_idf_poi() -> None:
    sample = {
        "@id": "https://data.datatourisme.fr/13/louvre-123",
        "dc:identifier": "TFO-123",
        "@type": ["schema:Museum", "CulturalSite"],
        "rdfs:label": {"fr": "Musée du Louvre", "en": "Louvre Museum"},
        "hasDescription": [{"shortDescription": {"fr": "Grand musée parisien"}}],
        "reducedMobilityAccess": True,
        "lastUpdateDatatourisme": "2026-11-01T10:00:00Z",
        "isLocatedAt": [
            {
                "schema:geo": {"schema:latitude": 48.8606, "schema:longitude": 2.3376},
                "schema:address": {
                    "schema:streetAddress": "Rue de Rivoli",
                    "schema:postalCode": "75001",
                    "schema:addressLocality": "Paris",
                },
                "schema:openingHoursSpecification": [
                    {"schema:opens": "09:00:00", "schema:closes": "18:00:00"}
                ],
            }
        ],
        "offers": [{"schema:priceSpecification": [{"schema:minPrice": 22.0}]}],
    }

    poi = parse_datatourisme_item(sample)
    assert poi is not None
    assert poi.id == "dt:TFO-123"
    assert poi.department == "75"
    assert poi.price_eur == 22.0
    assert poi.opening_hours_raw == "09:00:00-18:00:00"
    assert poi.raw_tags["wheelchair"] == "yes"


def test_parse_datatourisme_rest_v1_item() -> None:
    rest_item = {
        "uuid": "00104ecf-b338-3c07-aab7-e0e24880219b",
        "uri": "https://data.datatourisme.fr/19/ae8aa551",
        "label": {"@fr": "Musée Carnavalet"},
        "type": ["PointOfInterest", "Museum", "CulturalSite"],
        "hasDescription": [{"description": {"@fr": "Musée de l'histoire de Paris"}}],
        "isLocatedAt": [
            {
                "geo": {"latitude": 48.8573, "longitude": 2.3622},
                "address": [
                    {
                        "streetAddress": ["23 Rue de Sévigné"],
                        "postalCode": "75003",
                        "addressLocality": "Paris",
                        "hasAddressCity": {"insee": "75056", "label": {"@fr": "Paris"}},
                    }
                ],
            }
        ],
    }
    poi = parse_datatourisme_item(rest_item)
    assert poi is not None
    assert poi.id == "dt:00104ecf-b338-3c07-aab7-e0e24880219b"
    assert poi.name == "Musée Carnavalet"
    assert poi.department == "75"
    assert poi.address == "23 Rue de Sévigné, 75003, Paris"
    assert poi.description == "Musée de l'histoire de Paris"


def test_parse_datatourisme_skips_outside_idf() -> None:
    outside = {
        "dc:identifier": "LYON-1",
        "rdfs:label": {"fr": "Musée des Confluences"},
        "isLocatedAt": [
            {
                "schema:geo": {"schema:latitude": 45.7329, "schema:longitude": 4.8184},
                "schema:address": {"schema:postalCode": "69002", "schema:addressLocality": "Lyon"},
            }
        ],
    }
    assert parse_datatourisme_item(outside) is None


@pytest.mark.anyio
async def test_datatourisme_client_sends_api_key_header() -> None:
    captured_headers: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured_headers.update(dict(request.headers))
        return httpx.Response(
            200,
            json={
                "objects": [
                    {
                        "dc:identifier": "DT-99",
                        "rdfs:label": {"fr": "Parc de Saint-Cloud"},
                        "isLocatedAt": [
                            {
                                "schema:geo": {
                                    "schema:latitude": 48.838,
                                    "schema:longitude": 2.203,
                                },
                                "schema:address": {"schema:postalCode": "92210"},
                            }
                        ],
                    }
                ]
            },
        )

    client = DatatourismeClient(
        api_key="test-dt-key",
        min_interval_seconds=0.0,
        transport=httpx.MockTransport(handler),
    )
    pois = await client.fetch_idf_pois(departments=("92",), max_pages_per_department=1)
    assert captured_headers.get("x-api-key") == "test-dt-key"
    assert len(pois) == 1
    assert pois[0].department == "92"


def test_parse_osm_element_way_with_center_and_dietary() -> None:
    element = {
        "type": "way",
        "id": 424242,
        "center": {"lat": 48.8575, "lon": 2.3792},
        "tags": {
            "name": "Le Comptoir Oriental",
            "amenity": "restaurant",
            "addr:housenumber": "18",
            "addr:street": "Rue Oberkampf",
            "addr:postcode": "75011",
            "addr:city": "Paris",
            "diet:halal": "yes",
            "alcohol": "no",
            "wheelchair": "yes",
            "opening_hours": "Mo-Su 11:30-23:00",
        },
    }
    poi = parse_osm_element(element)
    assert poi is not None
    assert poi.id == "osm:way:424242"
    assert poi.department == "75"
    assert poi.address == "18 Rue Oberkampf, 75011, Paris"

    enriched = enrich_poi(poi)
    assert enriched.category == "restaurant"
    assert enriched.dietary_tags["halal"] == "verified"
    assert enriched.dietary_tags["no_pork"] == "verified"
    assert enriched.dietary_tags["no_alcohol"] == "verified"
    assert enriched.accessibility["pmr"] is True


@pytest.mark.anyio
async def test_osm_overpass_client_fetches_department() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "elements": [
                    {
                        "type": "node",
                        "id": 1001,
                        "lat": 48.9355,
                        "lon": 2.3598,
                        "tags": {
                            "name": "Basilique de Saint-Denis",
                            "historic": "monument",
                            "addr:postcode": "93200",
                        },
                    }
                ]
            },
        )

    client = OsmOverpassClient(
        min_interval_seconds=0.0,
        transport=httpx.MockTransport(handler),
    )
    pois = await client.fetch_department("93")
    assert len(pois) == 1
    assert pois[0].department == "93"


def test_deduplicate_merges_osm_and_datatourisme_keeping_dietary_tags() -> None:
    now = datetime.now(UTC)
    dt_poi = NormalizedPOI(
        id="dt:1",
        name="Musée d'Orsay",
        latitude=48.8600,
        longitude=2.3266,
        source="datatourisme",
        source_id="TFO-1",
        description="Musée impressionniste",
        price_eur=16.0,
        last_verified=now,
        sources_provenance={"datatourisme": "TFO-1"},
    )
    osm_poi = NormalizedPOI(
        id="osm:way:2",
        name="Musée d’Orsay",
        latitude=48.8601,
        longitude=2.3267,
        source="osm",
        source_id="way/2",
        raw_tags={"wheelchair": "yes", "tourism": "museum"},
        last_verified=now,
        sources_provenance={"osm": "way/2"},
    )
    far_poi = NormalizedPOI(
        id="osm:node:3",
        name="Jardin des Tuileries",
        latitude=48.8635,
        longitude=2.3275,
        source="osm",
        source_id="node/3",
        raw_tags={"leisure": "park"},
        last_verified=now,
        sources_provenance={"osm": "node/3"},
    )

    merged = deduplicate_pois([osm_poi, dt_poi, far_poi])
    assert len(merged) == 2
    orsay = next(p for p in merged if "Orsay" in p.name)
    assert orsay.source == "merged"
    assert orsay.price_eur == 16.0
    assert orsay.raw_tags["wheelchair"] == "yes"
    assert set(orsay.sources_provenance.keys()) == {"datatourisme", "osm"}


def test_dietary_never_guesses_halal_or_kosher_and_flags_bars() -> None:
    untagged_rest = NormalizedPOI(
        id="osm:node:55",
        name="Le Palais Oriental",
        latitude=48.85,
        longitude=2.35,
        source="osm",
        source_id="node/55",
        raw_tags={"amenity": "restaurant", "cuisine": "moroccan"},
    )
    enriched_rest = enrich_poi(untagged_rest)
    assert enriched_rest.dietary_tags["halal"] == "unknown"
    assert enriched_rest.dietary_tags["kosher"] == "unknown"

    bar = NormalizedPOI(
        id="osm:node:56",
        name="Le Bar du Coin",
        latitude=48.85,
        longitude=2.35,
        source="osm",
        source_id="node/56",
        raw_tags={"amenity": "bar"},
    )
    enriched_bar = enrich_poi(bar)
    assert enriched_bar.category == "bar_nightlife"
    assert enriched_bar.dietary_tags["no_alcohol"] == "false"


def test_gtfs_time_and_stop_parsing_filters_to_idf() -> None:
    assert parse_gtfs_time_seconds("08:30:15") == 8 * 3600 + 30 * 60 + 15
    assert parse_gtfs_time_seconds("25:10:00") == 25 * 3600 + 10 * 60

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        stops_csv = (
            "stop_id,stop_name,stop_lat,stop_lon,wheelchair_boarding,zone_id\n"
            "IDFM:1,Châtelet,48.8584,2.3470,1,1\n"
            "EXT:2,Lyon Part-Dieu,45.7606,4.8594,1,1\n"
        )
        zf.writestr("stops.txt", stops_csv)

    buf.seek(0)
    with zipfile.ZipFile(buf, "r") as zf:
        stops = parse_gtfs_stops(zf, idf_only=True)
    assert len(stops) == 1
    assert stops[0]["stop_id"] == "IDFM:1"
    assert stops[0]["wheelchair_boarding"] == 1


def test_opening_hours_normalization_and_window_check() -> None:
    osm_sched = normalize_opening_hours("Mo,Th 09:00-18:00; We 09:00-21:00")
    assert osm_sched["parsed"] is True
    assert osm_sched["mon"] == [["09:00", "18:00"]]
    assert osm_sched["tue"] == []
    assert is_open_during_window(osm_sched, 0, 10 * 60, 12 * 60) is True
    assert is_open_during_window(osm_sched, 1, 10 * 60, 12 * 60) is False
    assert is_open_during_window(normalize_opening_hours(None), 0, 600, 700) is None

    dt_sched = normalize_opening_hours(
        None,
        {"windows": [{"opens": "10:00:00", "closes": "19:00:00", "days": ["schema:Saturday"]}]},
    )
    assert dt_sched["parsed"] is True
    assert dt_sched["sat"] == [["10:00", "19:00"]]


def test_embedding_vector_dimension_and_similarity() -> None:
    v1 = compute_text_embedding("Musée du Louvre peinture art histoire Paris")
    v2 = compute_text_embedding("Musée d'Orsay art impressionniste Paris")
    v3 = compute_text_embedding("Parc d'attractions montagnes russes extérieur")
    assert len(v1) == EMBEDDING_DIM
    sim_art = sum(a * b for a, b in zip(v1, v2, strict=True))
    sim_park = sum(a * b for a, b in zip(v1, v3, strict=True))
    assert sim_art > sim_park
