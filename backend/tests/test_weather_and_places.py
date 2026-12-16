from __future__ import annotations

from contextlib import contextmanager
from datetime import date

import httpx
import pytest

from agents.tools import prim_client
from agents.tools.places_client import PlacesClient
from agents.tools.prim_client import PrimClient
from agents.tools.weather_client import WeatherClient
from backend.app.core.cache import RedisCache
from backend.tests.test_cache_and_prim import InMemoryRedis
from data.ingestion.acceslibre import AcceslibreClient


@pytest.mark.anyio
async def test_weather_client_detects_rain_caches_and_falls_back_stale() -> None:
    mem = InMemoryRedis()
    cache = RedisCache(client=mem)
    calls = {"count": 0}

    def ok_handler(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        return httpx.Response(
            200,
            json={
                "daily": {
                    "time": ["2026-12-12"],
                    "weather_code": [63],
                    "temperature_2m_min": [4.0],
                    "temperature_2m_max": [9.5],
                    "precipitation_sum": [5.2],
                    "precipitation_probability_max": [85],
                }
            },
        )

    client = WeatherClient(cache=cache, transport=httpx.MockTransport(ok_handler))
    snap = await client.get_daily_forecast(target_date=date(2026, 12, 12))
    assert snap.is_rainy is True
    assert snap.summary == "Pluie modérée"
    assert snap.source == "open-meteo"
    assert calls["count"] == 1

    # Cache hit avoids second HTTP request
    snap2 = await client.get_daily_forecast(target_date=date(2026, 12, 12))
    assert snap2.precipitation_mm == 5.2
    assert calls["count"] == 1

    # Simulate fresh expiry + upstream failure -> stale fallback
    for key in list(mem.store.keys()):
        if not key.endswith(":stale"):
            del mem.store[key]

    failing = WeatherClient(
        cache=cache,
        transport=httpx.MockTransport(lambda req: httpx.Response(503)),
    )
    snap3 = await failing.get_daily_forecast(target_date=date(2026, 12, 12))
    assert snap3.is_stale is True
    assert snap3.is_fallback is True
    assert snap3.is_rainy is True


@pytest.mark.anyio
async def test_places_client_fetches_paris_and_idf_events_with_cache() -> None:
    mem = InMemoryRedis()
    cache = RedisCache(client=mem)

    def handler(request: httpx.Request) -> httpx.Response:
        if "que-faire-a-paris" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "id": "101",
                            "title": "Exposition Photo",
                            "lat_lon": {"lat": 48.86, "lon": 2.35},
                            "address_zipcode": "75004",
                            "price_type": "gratuit",
                            "pmr": 1,
                        }
                    ]
                },
            )
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "uid": "oa-78",
                        "title_fr": "Concert à Versailles",
                        "location_coordinates": {"lat": 48.80, "lon": 2.13},
                        "location_postalcode": "78000",
                        "conditions_fr": "Entrée gratuite",
                        "accessibility": ["mi"],
                    }
                ]
            },
        )

    @contextmanager
    def dummy_session():
        yield None

    places = PlacesClient(
        session_factory=dummy_session,  # type: ignore[arg-type]
        cache=cache,
        transport=httpx.MockTransport(handler),
    )
    paris = await places.fetch_paris_events(free_only=True, pmr_only=True)
    assert paris["is_fallback"] is False
    assert len(paris["events"]) == 1
    assert paris["events"][0]["id"] == "qfap:101"
    assert paris["events"][0]["pmr"] is True

    idf = await places.fetch_idf_events(department="78", target_date="2026-12-12")
    assert idf["is_fallback"] is False
    assert len(idf["events"]) == 1
    assert idf["events"][0]["id"] == "oa:oa-78"
    assert idf["events"][0]["price_type"] == "gratuit"


@pytest.mark.anyio
async def test_acceslibre_client_parses_pmr_and_handles_missing_key() -> None:
    no_key = AcceslibreClient(api_key="")
    res_empty = await no_key.search_erp(query="Louvre")
    assert res_empty["is_fallback"] is True
    assert res_empty["results"] == []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("authorization") == "Api-Key acc-key"
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "nom": "Musée d'Orsay",
                        "commune": "Paris",
                        "code_postal": "75007",
                        "accessibilite": {
                            "entree": {"entree_plain_pied": True},
                            "cheminement_ext": {"cheminement_plain_pied": True},
                            "sanitaires": {"sanitaires_adaptes": True},
                        },
                    }
                ]
            },
        )

    client = AcceslibreClient(
        api_key="acc-key",
        cache=RedisCache(client=InMemoryRedis()),
        transport=httpx.MockTransport(handler),
    )
    res = await client.search_erp(query="Orsay", postal_code="75007")
    assert res["is_fallback"] is False
    assert res["results"][0]["pmr"] is True
    assert res["results"][0]["sanitaires_adaptes"] is True


@pytest.mark.anyio
async def test_prim_client_uses_gtfs_fallback_when_api_key_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    @contextmanager
    def dummy_session():
        yield object()

    def fake_nearest(session: object, **kwargs: object) -> list[dict[str, object]]:
        if kwargs["latitude"] == 48.8606:
            return [
                {
                    "stop_id": "S1",
                    "stop_name": "Palais Royal",
                    "latitude": 48.8625,
                    "longitude": 2.3365,
                    "distance_m": 220.0,
                }
            ]
        return [
            {
                "stop_id": "S2",
                "stop_name": "Châtelet",
                "latitude": 48.8584,
                "longitude": 2.3470,
                "distance_m": 180.0,
            }
        ]

    monkeypatch.setattr(prim_client, "find_nearest_stops", fake_nearest)
    monkeypatch.setattr(
        prim_client,
        "get_next_departures",
        lambda session, **kwargs: [
            {
                "route_short_name": "1",
                "departure_seconds": kwargs["after_seconds"] + 240,
            }
        ],
    )

    client = PrimClient(api_key="", cache=None, session_factory=dummy_session)  # type: ignore[arg-type]
    res = await client.search_journey(
        origin_lat=48.8606, origin_lon=2.3376, dest_lat=48.8580, dest_lon=2.3490
    )
    assert res.source == "gtfs_fallback"
    assert res.is_fallback is True
    assert res.legs[1].line_code == "1"
