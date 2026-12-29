"""The API plans with the user's profile and keeps what replanning needs."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from agents.nodes.replanner import run_replanner
from agents.nodes.validator import run_validator
from backend.app.main import app
from backend.app.services.profile_store import InMemoryProfileStore, get_profile_store
from backend.tests.test_plan_and_transport_api import _sample_pois, api_client  # noqa: F401

TRIP = {"date": "2026-12-14", "start_latitude": 48.8566, "start_longitude": 2.3522}


def _generate(client: TestClient, **extra: Any) -> dict[str, Any]:
    response = client.post(
        "/v1/plans", json={"trip_config": TRIP, "pois": _sample_pois(), **extra}
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_profile_is_used_and_disliked_places_are_left_out(api_client: TestClient) -> None:  # noqa: F811
    store = InMemoryProfileStore()
    app.dependency_overrides[get_profile_store] = lambda: store
    created = api_client.post("/v1/profiles", json={"answers": {}})
    profile_id = created.json()["profile"]["profile_id"]
    swipe = api_client.post(
        "/v1/swipes",
        json={
            "event_id": "11111111-1111-1111-1111-111111111111",
            "profile_id": profile_id,
            "poi_id": "seed:bistrot",
            "action": "negative",
            "poi_tags": [],
            "created_at": "2026-12-14T08:00:00Z",
        },
    )
    assert swipe.status_code == 200, swipe.text

    body = _generate(api_client, profile_id=profile_id)

    assert body["profile_id"] == profile_id
    assert [s["poi_id"] for s in body["steps"]] == ["seed:louvre"]


def test_unknown_profile_is_404(api_client: TestClient) -> None:  # noqa: F811
    app.dependency_overrides[get_profile_store] = InMemoryProfileStore
    response = api_client.post(
        "/v1/plans", json={"profile_id": "22222222-2222-2222-2222-222222222222"}
    )
    assert response.status_code == 404


def test_replan_keeps_travel_times_delay_and_closures(api_client: TestClient) -> None:  # noqa: F811
    planned = _generate(api_client)
    plan_url = f"/v1/plans/{planned['plan_id']}"
    louvre = _sample_pois()[0]
    from_hotel = api_client.get(
        "/v1/journeys",
        params={
            "origin_lat": TRIP["start_latitude"],
            "origin_lon": TRIP["start_longitude"],
            "dest_lat": louvre["latitude"],
            "dest_lon": louvre["longitude"],
        },
    ).json()["duration_minutes"]

    api_client.post(f"{plan_url}/events", json={"type": "closure", "poi_id": "seed:bistrot"})
    later = api_client.post(f"{plan_url}/events", json={"type": "delay", "delay_minutes": 60})

    steps = later.json()["steps"]
    # The closed place stays closed, and the louvre leg keeps its real travel time.
    assert [s["poi_id"] for s in steps] == ["seed:louvre"]
    assert steps[0]["travel_minutes"] == from_hotel
    assert steps[0]["start_min"] >= 10 * 60


def test_validator_feedback_changes_the_next_attempt() -> None:
    pois = _sample_pois()
    trip = {**TRIP, "budget_eur": 30.0}
    steps = [
        {"poi_id": p["id"], "start_min": start, "end_min": start + 60, "travel_minutes": 10}
        for p, start in zip(pois, (600, 720), strict=True)
    ]
    state: dict[str, Any] = {
        "trip_config": trip,
        "pois": pois,
        "plan_steps": steps,
        "scores_by_id": {"seed:louvre": 1.0, "seed:bistrot": 0.5},
    }
    checked = run_validator(state)
    assert checked["rejected_poi_ids"] == ["seed:bistrot"]

    retried = run_replanner({**state, **checked, "live_event": {"type": "delay"}})

    assert retried["excluded_poi_ids"] == ["seed:bistrot"]
    assert [s["poi_id"] for s in retried["plan_steps"]] == ["seed:louvre"]
    # The delay was applied by the first attempt, not again on the retry.
    assert "day_start_min" not in retried["trip_config"]


def test_plan_keeps_a_readable_message_log(api_client: TestClient) -> None:  # noqa: F811
    planned = _generate(api_client, locked_ids=["seed:louvre"])
    url = f"/v1/plans/{planned['plan_id']}"
    refused = api_client.post(f"{url}/events", json={"type": "closure", "poi_id": "seed:unknown"})
    assert refused.status_code == 409
    assert "not in the plan" in refused.json()["detail"]
    api_client.post(f"{url}/events", json={"type": "closure", "poi_id": "seed:bistrot"})

    log = api_client.get(f"{url}/messages", params={"format": "text"}).text

    assert "traveller -> guardian: REQUEST" in log
    assert "guardian -> traveller: AGREE" in log
    assert "planner -> validator: PROPOSE" in log
    assert "validator -> planner: ACCEPT-PROPOSAL" in log
    assert "replanner -> traveller: REFUSE" in log
    assert "replanner -> traveller: INFORM done=True" in log
