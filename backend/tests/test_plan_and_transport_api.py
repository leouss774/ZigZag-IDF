from __future__ import annotations

import httpx
import pytest
from fastapi.testclient import TestClient

from agents.llm.client import LLMClient
from agents.tools.prim_client import PrimClient
from agents.tools.weather_client import WeatherClient
from backend.app.api import plan as plan_api
from backend.app.api import transport as transport_api
from backend.app.db.models.plan import PlanRecord
from backend.app.db.session import get_db
from backend.app.main import app


class FakeDBSession:
    """Minimal in-memory SQLAlchemy Session stand-in for API unit tests."""

    def __init__(self, store: dict[str, PlanRecord]) -> None:
        self.store = store

    def add(self, obj: PlanRecord) -> None:
        self.store[obj.id] = obj

    def get(self, model: type[PlanRecord], key: str) -> PlanRecord | None:
        return self.store.get(key)

    def commit(self) -> None:
        return None

    def refresh(self, obj: PlanRecord) -> None:
        return None

    def delete(self, obj: PlanRecord) -> None:
        self.store.pop(obj.id, None)

    def scalars(self, stmt: object) -> object:
        items = list(self.store.values())

        class _Res:
            def all(self_inner) -> list[PlanRecord]:
                return items

        return _Res()


def _sample_pois() -> list[dict]:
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


@pytest.fixture()
def api_client() -> TestClient:
    store: dict[str, PlanRecord] = {}
    fake_db = FakeDBSession(store)

    weather_mock = WeatherClient(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                json={
                    "daily": {
                        "time": ["2026-12-14"],
                        "weather_code": [1],
                        "temperature_2m_min": [6.0],
                        "temperature_2m_max": [12.0],
                        "precipitation_sum": [0.0],
                        "precipitation_probability_max": [10],
                    }
                },
            )
        )
    )
    prim_mock = PrimClient(api_key="", cache=None)
    llm_mock = LLMClient(api_key="", cache=None)

    app.dependency_overrides[get_db] = lambda: fake_db
    app.dependency_overrides[plan_api.get_weather_client] = lambda: weather_mock
    app.dependency_overrides[plan_api.get_prim_client] = lambda: prim_mock
    app.dependency_overrides[transport_api.get_prim_client] = lambda: prim_mock
    app.dependency_overrides[plan_api.get_llm_client] = lambda: llm_mock

    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


def test_plan_lifecycle_generate_get_replan_steps_and_ics(api_client: TestClient) -> None:
    gen = api_client.post(
        "/v1/plans",
        json={
            "user_id": "u1",
            "trip_config": {
                "date": "2026-12-14",
                "start_latitude": 48.8566,
                "start_longitude": 2.3522,
                "budget_eur": 60.0,
                "hard_constraints": {"dietary": ["halal"], "pmr": True},
            },
            "pois": _sample_pois(),
            "locked_ids": ["seed:louvre"],
        },
    )
    assert gen.status_code == 201
    body = gen.json()
    plan_id = body["plan_id"]
    assert gen.headers["location"] == body["links"]["self"] == f"/v1/plans/{plan_id}"
    assert body["is_valid"] is True
    assert len(body["steps"]) == 2
    assert "Musée du Louvre" in body["narrative"]

    fetched = api_client.get(f"/v1/plans/{plan_id}")
    assert fetched.status_code == 200
    assert fetched.json()["plan_id"] == plan_id

    replanned = api_client.post(
        f"/v1/plans/{plan_id}/events",
        json={"type": "closure", "poi_id": "seed:bistrot"},
    )
    assert replanned.status_code == 200
    re_body = replanned.json()
    assert [s["poi_id"] for s in re_body["steps"]] == ["seed:louvre"]
    assert "Fermeture imprévue" in (re_body["replan_reason"] or "")

    patched = api_client.patch(
        f"/v1/plans/{plan_id}",
        json={"locked_ids": ["seed:louvre"], "excluded_poi_ids": []},
    )
    assert patched.status_code == 200
    assert len(patched.json()["steps"]) == 2

    ics = api_client.get(f"/v1/plans/{plan_id}/export.ics")
    assert ics.status_code == 200
    assert "text/calendar" in ics.headers["content-type"]
    assert "BEGIN:VCALENDAR" in ics.text
    assert "Musée du Louvre" in ics.text

    listed = api_client.get("/v1/plans", params={"user_id": "u1"})
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    exported_json = api_client.get(f"/v1/plans/{plan_id}/export.json")
    assert exported_json.status_code == 200
    assert exported_json.json()["plan_id"] == plan_id

    deleted = api_client.delete(f"/v1/plans/{plan_id}")
    assert deleted.status_code == 204
    assert api_client.get(f"/v1/plans/{plan_id}").status_code == 404


def test_transport_endpoints_and_404_plan(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert api_client.get("/v1/plans/nonexistent").status_code == 404

    journey = api_client.get(
        "/v1/journeys",
        params={
            "origin_lat": 48.8606,
            "origin_lon": 2.3376,
            "dest_lat": 48.8049,
            "dest_lon": 2.1204,
        },
    )
    assert journey.status_code == 200
    assert journey.json()["source"] == "haversine_fallback"

    disruptions = api_client.get("/v1/disruptions")
    assert disruptions.status_code == 200
    assert disruptions.json()["is_fallback"] is True

    monkeypatch.setattr(
        transport_api,
        "find_nearest_stops",
        lambda db, **kw: [{"stop_id": "S1", "stop_name": "Louvre-Rivoli", "distance_m": 120.0}],
    )
    stops = api_client.get(
        "/v1/stops",
        params={"latitude": 48.8606, "longitude": 2.3376},
    )
    assert stops.status_code == 200
    assert stops.json()["stops"][0]["stop_id"] == "S1"
