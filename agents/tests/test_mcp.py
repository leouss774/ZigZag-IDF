"""Agents reach the data sources through MCP, and survive a server that is down."""

import asyncio
from contextlib import contextmanager
from datetime import date

import httpx

from agents.mcp_servers import places, transport, weather
from agents.tools.mcp_client import (
    McpPlacesClient,
    McpPrimClient,
    McpServerLink,
    McpWeatherClient,
)
from agents.tools.places_client import PlacesClient
from agents.tools.prim_client import PrimClient
from agents.tools.weather_client import WeatherClient

DEAD = McpServerLink("http://127.0.0.1:1/mcp")


@contextmanager
def _no_db():
    yield None


def _weather() -> WeatherClient:
    daily = {"time": ["2027-01-04"], "weather_code": [61], "precipitation_sum": [4.0]}
    mock = httpx.MockTransport(lambda request: httpx.Response(200, json={"daily": daily}))
    return WeatherClient(transport=mock)


def test_weather_tool_returns_the_same_snapshot() -> None:
    client = McpWeatherClient(McpServerLink(weather.create_server(_weather())))

    snapshot = asyncio.run(client.get_daily_forecast(target_date=date(2027, 1, 4)))

    assert snapshot.is_rainy and snapshot.uncertainty_reason is None


def test_journey_tool() -> None:
    server = transport.create_server(PrimClient(api_key="", cache=None))
    client = McpPrimClient(McpServerLink(server), api_key="", cache=None)

    journey = asyncio.run(
        client.search_journey(origin_lat=48.86, origin_lon=2.33, dest_lat=48.80, dest_lon=2.12)
    )

    assert journey.source == "haversine_fallback" and journey.duration_minutes > 0


def test_places_tool_works_for_synchronous_agents_inside_a_loop(monkeypatch) -> None:
    backend = PlacesClient(session_factory=_no_db)
    monkeypatch.setattr(backend, "search_pois", lambda **query: [{"id": query["categories"][0]}])
    client = McpPlacesClient(
        McpServerLink(places.create_server(backend)), session_factory=_no_db
    )

    async def inside_loop() -> list:
        return client.search_pois(categories=("museum",))

    assert asyncio.run(inside_loop()) == [{"id": "museum"}]


def test_a_server_that_is_down_is_bypassed_and_reported() -> None:
    client = McpWeatherClient(DEAD, transport=_weather()._transport)

    snapshot = asyncio.run(client.get_daily_forecast())

    assert "called directly" in (snapshot.uncertainty_reason or "")


def test_servers_announce_their_tools() -> None:
    link = McpServerLink(transport.create_server(PrimClient(api_key="", cache=None)))

    names = [tool["name"] for tool in asyncio.run(link.list_tools())]

    assert names == ["search_journey", "get_line_disruptions"]
