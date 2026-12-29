from dataclasses import replace
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api.profile import questionnaire_router, router
from backend.app.services.profile_store import InMemoryProfileStore, get_profile_store
from personalization.questionnaire import QUESTIONNAIRE

# Standalone app: only the profile router, without the settings-dependent main app.
app = FastAPI()
app.include_router(router, prefix="/v1")
app.include_router(questionnaire_router, prefix="/v1")


@pytest.fixture
def store() -> InMemoryProfileStore:
    return InMemoryProfileStore()


@pytest.fixture
def client(store: InMemoryProfileStore) -> TestClient:
    app.dependency_overrides[get_profile_store] = lambda: store
    yield TestClient(app)
    app.dependency_overrides.clear()


def answers(value: int | None) -> dict[str, int | None]:
    return {question.question_id: value for question in QUESTIONNAIRE}


def test_questionnaire_lists_questions_without_trait_mappings(client: TestClient) -> None:
    body = client.get("/v1/questionnaire").json()

    assert len(body["questions"]) == len(QUESTIONNAIRE)
    assert set(body["questions"][0]) == {"question_id", "text", "kind"}
    assert (body["scale_min"], body["scale_max"]) == (1, 5)


def test_create_then_get_profile(client: TestClient, store: InMemoryProfileStore) -> None:
    created = client.post("/v1/profiles", json={"answers": answers(5)})

    assert created.status_code == 201
    body = created.json()
    assert body["completion"] == 1.0
    assert body["profile"]["traits"]["exploration"] == {"score": 1.0, "confidence": 1.0}

    profile_id = body["profile"]["profile_id"]
    assert store.get(UUID(profile_id)).questionnaire_baseline["exploration"]["score"] == 1.0
    assert client.get(f"/v1/profiles/{profile_id}").json() == body


def test_skipped_answers_lower_completion(client: TestClient) -> None:
    partial = answers(None) | {"adjective.exploration": 4}

    body = client.post("/v1/profiles", json={"answers": partial}).json()

    assert list(body["profile"]["traits"]) == ["exploration"]
    assert 0 < body["completion"] < 1


def test_retake_keeps_identity_and_replays_swipes(
    client: TestClient, store: InMemoryProfileStore
) -> None:
    profile_id = client.post("/v1/profiles", json={"answers": answers(5)}).json()["profile"][
        "profile_id"
    ]
    record = store.get(UUID(profile_id))
    store.save(
        replace(
            record,
            active_swipe_feedback={"poi-1": {"direction": "negative", "poi_tags": ["quiet"]}},
        )
    )

    retaken = client.put(f"/v1/profiles/{profile_id}/questionnaire", json={"answers": answers(3)})

    assert retaken.status_code == 200
    traits = retaken.json()["profile"]["traits"]
    assert retaken.json()["profile"]["profile_id"] == profile_id
    assert traits["exploration"]["score"] == 0.5
    assert traits["contemplation"]["score"] < 0.5
    assert store.get(UUID(profile_id)).active_swipe_feedback


@pytest.mark.parametrize(
    "payload",
    [{"answers": {"adjective.exploration": 6}}, {"answers": {"unknown.question": 3}}, {}],
)
def test_invalid_submissions_are_rejected(client: TestClient, payload: dict) -> None:
    assert client.post("/v1/profiles", json=payload).status_code == 422


def test_unknown_profile_returns_404(client: TestClient) -> None:
    assert client.get(f"/v1/profiles/{uuid4()}").status_code == 404
    response = client.put(f"/v1/profiles/{uuid4()}/questionnaire", json={"answers": answers(3)})
    assert response.status_code == 404
