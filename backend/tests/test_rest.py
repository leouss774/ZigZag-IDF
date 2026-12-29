"""Authentication, error format and versioning."""

import pytest
from fastapi.testclient import TestClient

from backend.app.config import settings
from backend.app.main import app

client = TestClient(app)


def test_v1_needs_the_api_key_but_health_does_not(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "api_key", "secret")

    refused = client.get("/v1/questionnaire")

    assert refused.status_code == 401
    assert refused.headers["content-type"] == "application/problem+json"
    assert refused.headers["www-authenticate"] == "APIKey"
    assert client.get("/v1/questionnaire", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.get("/v1/questionnaire", headers={"X-API-Key": "secret"}).status_code == 200
    assert client.get("/health").status_code == 200


def test_errors_are_problem_details() -> None:
    missing = client.get("/questionnaire")
    invalid = client.post("/v1/swipes", json={})

    assert missing.json() == {
        "type": "about:blank",
        "title": "Not Found",
        "status": 404,
        "detail": "Not Found",
        "instance": "/questionnaire",
    }
    assert invalid.status_code == 422
    assert {"field": "body.poi_id", "message": "Field required"} in invalid.json()["errors"]
