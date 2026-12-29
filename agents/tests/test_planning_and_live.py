from __future__ import annotations

from contextlib import contextmanager

import httpx
import pytest

from agents.graph.subgraphs.live import build_live_subgraph
from agents.graph.subgraphs.planning import build_planning_subgraph
from agents.nodes.dining import run_dining
from agents.nodes.events import run_events
from agents.nodes.poi_discovery import run_poi_discovery
from agents.tools.places_client import PlacesClient
from agents.tools.prim_client import PrimClient
from agents.tools.weather_client import WeatherClient


def _test_pois() -> list[dict]:
    return [
        {
            "id": "seed:louvre",
            "name": "Musée du Louvre",
            "category": "museum",
            "latitude": 48.8606,
            "longitude": 2.3376,
            "indoor": True,
            "typical_duration_min": 120,
            "price_eur": 22.0,
            "dietary_tags": {"halal": "unknown"},
            "accessibility": {"pmr": True},
            "opening_hours": {"parsed": True, "mon": [["09:00", "18:00"]]},
        },
        {
            "id": "seed:park",
            "name": "Jardin du Luxembourg",
            "category": "park_garden",
            "latitude": 48.8462,
            "longitude": 2.3372,
            "indoor": False,
            "typical_duration_min": 60,
            "price_eur": 0.0,
            "dietary_tags": {"halal": "unknown"},
            "accessibility": {"pmr": True},
            "opening_hours": {"parsed": True, "mon": [["08:00", "20:00"]]},
        },
        {
            "id": "seed:bistrot",
            "name": "Le Comptoir Oriental",
            "category": "restaurant",
            "latitude": 48.8575,
            "longitude": 2.3792,
            "indoor": True,
            "typical_duration_min": 60,
            "price_eur": 24.0,
            "dietary_tags": {"halal": "verified", "no_pork": "verified"},
            "accessibility": {"pmr": True},
            "opening_hours": {"parsed": True, "mon": [["11:30", "23:00"]]},
        },
    ]


def test_discovery_and_dining_nodes_enforce_hard_constraints(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    @contextmanager
    def dummy_session():
        yield None

    places = PlacesClient(session_factory=dummy_session)  # type: ignore[arg-type]
    monkeypatch.setattr(places, "search_pois", lambda **kw: _test_pois()[:1])
    res_disc = run_poi_discovery(
        {"trip_config": {"hard_constraints": {"pmr": True}}},
        places_client=places,
    )
    assert len(res_disc["pois"]) == 1

    monkeypatch.setattr(places, "search_pois", lambda **kw: [_test_pois()[2]])
    res_din = run_dining(
        {"trip_config": {"hard_constraints": {"dietary": ["halal"], "pmr": True}}},
        places_client=places,
    )
    assert len(res_din["pois"]) == 1
    assert res_din["pois"][0]["dietary_tags"]["halal"] == "verified"


@pytest.mark.anyio
async def test_events_node_fetches_paris_and_idf_events() -> None:
    @contextmanager
    def dummy_session():
        yield None

    def handler(request: httpx.Request) -> httpx.Response:
        if "que-faire-a-paris" in str(request.url):
            paris = {
                "id": "1",
                "title": "Expo Paris",
                "lat_lon": {"lat": 48.86, "lon": 2.35},
                "date_start": "2026-12-01",
                "date_end": "2026-12-31",
            }
            return httpx.Response(200, json={"results": [paris]})
        versailles = {
            "uid": "2",
            "title_fr": "Expo Versailles",
            "location_coordinates": {"lat": 48.80, "lon": 2.12},
            "firstdate_begin": "2026-12-14",
            "lastdate_end": "2026-12-14",
        }
        return httpx.Response(200, json={"results": [versailles]})

    places = PlacesClient(
        session_factory=dummy_session,  # type: ignore[arg-type]
        transport=httpx.MockTransport(handler),
    )
    res = await run_events(
        {
            "trip_config": {
                "departments": ["75", "78"],
                "date": "2026-12-14",
                "search_radius_m": 30_000,
            }
        },
        places_client=places,
    )
    assert len(res["events"]) == 2


@pytest.mark.anyio
async def test_planning_and_live_subgraphs_end_to_end() -> None:
    weather_rainy = WeatherClient(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                json={
                    "daily": {
                        "time": ["2026-12-14"],
                        "weather_code": [63],
                        "temperature_2m_min": [5.0],
                        "temperature_2m_max": [10.0],
                        "precipitation_sum": [6.0],
                        "precipitation_probability_max": [90],
                    }
                },
            )
        )
    )
    prim = PrimClient(api_key="", cache=None)

    planning_graph = build_planning_subgraph(prim_client=prim, weather_client=weather_rainy)
    plan_out = await planning_graph.ainvoke(
        {
            "trip_config": {
                "date": "2026-12-14",
                "start_latitude": 48.8566,
                "start_longitude": 2.3522,
                "budget_eur": 60.0,
                "hard_constraints": {"dietary": ["halal"], "pmr": True},
            },
            "pois": _test_pois(),
            "locked_ids": ["seed:louvre"],
        }
    )
    assert plan_out["is_valid"] is True
    step_ids = [s["poi_id"] for s in plan_out["plan_steps"]]
    assert "seed:louvre" in step_ids
    # Outdoor park must be excluded when Open-Meteo reports rain
    assert "seed:park" not in step_ids

    # Live subgraph handles unexpected closure of seed:bistrot
    live_graph = build_live_subgraph(prim_client=prim, weather_client=weather_rainy)
    live_out = await live_graph.ainvoke(
        {
            **plan_out,
            "live_event": {"type": "closure", "poi_id": "seed:bistrot"},
        }
    )
    assert live_out["is_valid"] is True
    assert "seed:bistrot" not in [s["poi_id"] for s in live_out["plan_steps"]]
    assert "Fermeture imprévue" in live_out["replan_reason"]
