from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api import cards, profile
from backend.app.services.profile_store import InMemoryProfileStore, get_profile_store
from personalization.questionnaire import QUESTIONNAIRE

# Standalone app: profile and cards routers, without the settings-dependent main app.
app = FastAPI()
app.include_router(profile.router, prefix="/v1")
app.include_router(cards.router, prefix="/v1")

POIS = [
    {"id": "bar", "name": "Bar", "latitude": 48.86, "longitude": 2.35, "tags": []},
    {"id": "garden", "name": "Jardin", "latitude": 48.85, "longitude": 2.35, "tags": ["quiet"]},
    {"id": "museum", "name": "Musée", "latitude": 48.85, "longitude": 2.35, "tags": ["scenic"]},
]


@pytest.fixture
def client() -> TestClient:
    store = InMemoryProfileStore()
    app.dependency_overrides[get_profile_store] = lambda: store
    app.dependency_overrides[cards.get_poi_discovery] = lambda: lambda trip_config: POIS
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def profile_id(client: TestClient) -> str:
    answers = {question.question_id: 3 for question in QUESTIONNAIRE}
    return client.post("/v1/profiles", json={"answers": answers}).json()["profile"]["profile_id"]


def deck(client: TestClient, profile_id: str) -> list[dict]:
    response = client.post("/v1/decks", json={"profile_id": profile_id})
    assert response.status_code == 200
    return response.json()["cards"]


def swipe(client: TestClient, profile_id: str, poi_id: str, action: str, **extra) -> dict:
    tags = next(p["tags"] for p in POIS if p["id"] == poi_id)
    payload = {"profile_id": profile_id, "poi_id": poi_id, "action": action, "poi_tags": tags}
    response = client.post("/v1/swipes", json=payload | extra)
    assert response.status_code == 200
    return response.json()


def contemplation(body: dict) -> float:
    return body["profile"]["traits"]["contemplation"]["score"]


def test_deck_ranks_personalized_pois_first(client: TestClient, profile_id: str) -> None:
    cards_ = deck(client, profile_id)

    assert [c["poi"]["id"] for c in cards_] == ["garden", "museum", "bar"]
    assert cards_[0]["affinity_score"] == 0.5
    assert cards_[2]["affinity_score"] is None


def test_positive_swipe_updates_profile_and_leaves_the_deck(
    client: TestClient, profile_id: str
) -> None:
    body = swipe(client, profile_id, "garden", "positive")

    assert contemplation(body) > 0.5
    assert "garden" not in [c["poi"]["id"] for c in deck(client, profile_id)]


def test_latest_swipe_on_a_poi_replaces_the_previous_one(
    client: TestClient, profile_id: str
) -> None:
    swipe(client, profile_id, "garden", "positive")
    body = swipe(client, profile_id, "garden", "negative")

    assert contemplation(body) == pytest.approx(0.5 - 0.05 * 0.9)


def test_cancelling_swipes_restore_the_baseline(client: TestClient, profile_id: str) -> None:
    swipe(client, profile_id, "garden", "positive")
    museum = {"poi_tags": ["quiet"]}
    body = swipe(client, profile_id, "museum", "negative", **museum)

    assert contemplation(body) == pytest.approx(0.5)


def test_pass_hides_the_card_without_changing_the_profile(
    client: TestClient, profile_id: str
) -> None:
    body = swipe(client, profile_id, "garden", "pass")

    assert contemplation(body) == 0.5
    assert "garden" not in [c["poi"]["id"] for c in deck(client, profile_id)]


def test_retried_event_is_applied_once(client: TestClient, profile_id: str) -> None:
    event_id = str(uuid4())
    first = swipe(client, profile_id, "garden", "positive", event_id=event_id)
    # Same event replayed, even with a different action, is ignored.
    second = swipe(client, profile_id, "garden", "negative", event_id=event_id)

    assert second == first


def test_unknown_profile_returns_404(client: TestClient) -> None:
    assert client.post("/v1/decks", json={"profile_id": str(uuid4())}).status_code == 404
    payload = {"profile_id": str(uuid4()), "poi_id": "garden", "action": "positive"}
    assert client.post("/v1/swipes", json=payload).status_code == 404


def test_invalid_swipe_action_is_rejected(client: TestClient, profile_id: str) -> None:
    payload = {"profile_id": profile_id, "poi_id": "garden", "action": "maybe"}
    assert client.post("/v1/swipes", json=payload).status_code == 422


def test_concurrent_modification_returns_409(client: TestClient, profile_id: str) -> None:
    store = app.dependency_overrides[get_profile_store]()
    stale = store.get(UUID(profile_id))
    swipe(client, profile_id, "garden", "positive")

    def stale_get(_profile_id):
        return stale

    store.get = stale_get
    payload = {"profile_id": profile_id, "poi_id": "museum", "action": "negative"}
    assert client.post("/v1/swipes", json=payload).status_code == 409
