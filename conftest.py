"""Tests run without authentication and without MCP, whatever the environment says."""

import pytest

from backend.app.config import settings


@pytest.fixture(autouse=True)
def _isolated_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("api_key", "mcp_weather_url", "mcp_transport_url", "mcp_places_url"):
        monkeypatch.setattr(settings, name, "")
