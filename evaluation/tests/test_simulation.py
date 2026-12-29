"""The simulation runs the real agents on a small fake town."""

import asyncio
from typing import Any

from fastapi.testclient import TestClient

from agents.llm.client import LLMClient
from agents.tools.prim_client import JourneyResult
from backend.app.api.simulation import get_simulation_clients
from backend.app.main import app
from evaluation.simulation import Clients, SimulationInput, _ForecastDry, p95, simulate


def _poi(name: str, category: str, *, pmr: bool, indoor: bool, price: float) -> dict[str, Any]:
    return {
        "id": name,
        "name": name,
        "category": category,
        "latitude": 48.857,
        "longitude": 2.353,
        "tags": [],
        "price_eur": price,
        "indoor": indoor,
        "typical_duration_min": 60,
        "accessibility": {"pmr": pmr},
        "opening_hours": None,
        "dietary_tags": {},
    }


POIS = [
    _poi("museum", "museum", pmr=True, indoor=True, price=15.0),
    _poi("garden", "park_garden", pmr=True, indoor=False, price=0.0),
    _poi("tower", "monument", pmr=False, indoor=True, price=0.0),
]


class _Places:
    def search_pois(self, **query: Any) -> list[dict[str, Any]]:
        if "museum" not in (query.get("categories") or ()):
            return []
        return [dict(p) for p in POIS if p["accessibility"]["pmr"] or not query.get("require_pmr")]

    async def fetch_paris_events(self, **_: Any) -> dict[str, Any]:
        return {"events": []}

    async def fetch_idf_events(self, **_: Any) -> dict[str, Any]:
        return {"events": []}


class _Prim:
    async def search_journey(self, **_: Any) -> JourneyResult:
        return JourneyResult(duration_minutes=20, source="test")

    async def get_line_disruptions(self, line_id: str | None = None) -> dict[str, Any]:
        return {"disruptions": []}


def _clients() -> Clients:
    return Clients(_Places(), _Prim(), _ForecastDry(), LLMClient(api_key=""))


def _run(**inputs: Any):
    return asyncio.run(simulate(SimulationInput(**inputs), _clients()))


def test_rain_removes_outdoor_visits() -> None:
    result = _run(event="rain")

    assert result.before.metrics.outdoor_visits == 1
    assert result.after.metrics.outdoor_visits == 0
    assert result.removed == ["garden"]
    assert result.after.metrics.violations == 0


def test_tight_budget_is_vetoed_by_the_guardian() -> None:
    result = _run(budget_eur=5)

    assert result.removed == ["museum"]
    assert result.after.metrics.vetoed == 1
    assert result.after.metrics.cost_eur == 0


def test_guardian_refuses_to_keep_an_inaccessible_place() -> None:
    result = _run(reduced_mobility=True, insist=True)

    assert "tower" in result.removed
    assert result.after.metrics.feasible
    assert any(
        m.sender == "guardian" and m.performative == "refuse" and "tower" in m.summary
        for m in result.conversation
    )


def test_closure_replaces_the_first_place() -> None:
    result = _run(event="closure")

    assert result.refusal is None
    assert result.before.steps[0].poi_id in result.removed


def test_p95_takes_the_slow_end() -> None:
    assert p95([float(n) for n in range(1, 21)]) == 19.0


def test_api_returns_both_days_and_the_conversation() -> None:
    app.dependency_overrides[get_simulation_clients] = _clients
    try:
        response = TestClient(app).post("/v1/simulations", json={"event": "delay"})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["before"]["steps"] and body["after"]["steps"]
    assert any(m["receiver"] == "replanner" for m in body["conversation"])
