"""MCP side of the agents: the same interfaces as the direct clients, over MCP.

Each ``Mcp*`` class replaces a method with a tool call. If the server cannot answer,
the parent method runs locally: a day can still be planned, and the log says so.
"""

import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from typing import Any

from mcp import Client

from agents.tools.places_client import PlacesClient
from agents.tools.prim_client import JourneyResult, PrimClient
from agents.tools.weather_client import WeatherClient, WeatherSnapshot
from backend.app.config import settings
from backend.app.core.cache import get_cache
from backend.app.db.session import SessionLocal

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 20.0


class McpUnavailable(RuntimeError):
    """The server could not be reached, or the tool failed."""


class McpServerLink:
    """One MCP server, given by its URL (or a server object, in tests)."""

    def __init__(self, server: Any) -> None:
        self.server = server

    async def call(self, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
        try:
            # The callers validate results themselves: skip the SDK's extra tools/list.
            async with Client(
                self.server,
                read_timeout_seconds=TIMEOUT_SECONDS,
                validate_tool_results=False,
            ) as client:
                result = await client.call_tool(tool, arguments)
        except Exception as exc:  # network, protocol and timeout errors alike
            logger.warning("MCP call %s failed: %s", tool, exc)
            raise McpUnavailable(f"MCP tool {tool} unreachable") from exc
        if result.is_error or result.structured_content is None:
            logger.warning("MCP tool %s returned an error", tool)
            raise McpUnavailable(f"MCP tool {tool} failed")
        logger.info("MCP call %s", tool)
        return result.structured_content

    def call_sync(self, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """For synchronous callers, including those inside a running event loop."""
        with ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, self.call(tool, arguments)).result()

    async def list_tools(self) -> list[dict[str, Any]]:
        """Tools the server announces at run time."""
        try:
            async with Client(self.server, read_timeout_seconds=TIMEOUT_SECONDS) as client:
                listed = await client.list_tools()
        except Exception as exc:
            raise McpUnavailable("MCP server unreachable") from exc
        return [
            {"name": t.name, "description": t.description, "input_schema": t.input_schema}
            for t in listed.tools
        ]


class McpWeatherClient(WeatherClient):
    def __init__(self, link: McpServerLink, **fallback: Any) -> None:
        super().__init__(**fallback)
        self.link = link

    async def get_daily_forecast(
        self,
        *,
        latitude: float = 48.8566,
        longitude: float = 2.3522,
        target_date: date | None = None,
    ) -> WeatherSnapshot:
        arguments = {
            "latitude": latitude,
            "longitude": longitude,
            "target_date": target_date.isoformat() if target_date else None,
        }
        try:
            data = await self.link.call("get_daily_forecast", arguments)
        except McpUnavailable as exc:
            local = await super().get_daily_forecast(
                latitude=latitude, longitude=longitude, target_date=target_date
            )
            return local.model_copy(update={"uncertainty_reason": f"{exc}; called directly"})
        return WeatherSnapshot.model_validate(data)


class McpPrimClient(PrimClient):
    def __init__(self, link: McpServerLink, **fallback: Any) -> None:
        super().__init__(**fallback)
        self.link = link

    async def search_journey(self, **journey: Any) -> JourneyResult:
        # ``departure_dt`` is not sent: the server plans from the current time.
        arguments = {k: v for k, v in journey.items() if k != "departure_dt"}
        try:
            data = await self.link.call("search_journey", arguments)
        except McpUnavailable:
            return await super().search_journey(**journey)
        return JourneyResult.model_validate(data)

    async def get_line_disruptions(self, line_id: str | None = None) -> dict[str, Any]:
        try:
            return await self.link.call("get_line_disruptions", {"line_id": line_id})
        except McpUnavailable as exc:
            local = await super().get_line_disruptions(line_id=line_id)
            return {**local, "uncertainty_reason": f"{exc}; called directly"}


def _plain(arguments: dict[str, Any]) -> dict[str, Any]:
    """Tuples (category constants) become the lists that JSON carries."""
    return {k: list(v) if isinstance(v, tuple) else v for k, v in arguments.items()}


class McpPlacesClient(PlacesClient):
    def __init__(self, link: McpServerLink, **fallback: Any) -> None:
        super().__init__(**fallback)
        self.link = link

    def search_pois(self, **query: Any) -> list[dict[str, Any]]:
        try:
            return self.link.call_sync("search_pois", _plain(query))["pois"]
        except McpUnavailable:
            return super().search_pois(**query)

    def search_pois_semantic(self, **query: Any) -> list[dict[str, Any]]:
        try:
            return self.link.call_sync("search_pois_semantic", _plain(query))["pois"]
        except McpUnavailable:
            return super().search_pois_semantic(**query)

    async def fetch_paris_events(self, **query: Any) -> dict[str, Any]:
        try:
            return await self.link.call("fetch_paris_events", query)
        except McpUnavailable:
            return await super().fetch_paris_events(**query)

    async def fetch_idf_events(self, **query: Any) -> dict[str, Any]:
        try:
            return await self.link.call("fetch_idf_events", query)
        except McpUnavailable:
            return await super().fetch_idf_events(**query)


def configured_servers() -> dict[str, McpServerLink]:
    urls = {
        "weather": settings.mcp_weather_url,
        "transport": settings.mcp_transport_url,
        "places": settings.mcp_places_url,
    }
    return {name: McpServerLink(url) for name, url in urls.items() if url}


def make_weather_client() -> WeatherClient:
    """Over MCP when ``MCP_WEATHER_URL`` is set, otherwise direct."""
    link = configured_servers().get("weather")
    cache = get_cache()
    return McpWeatherClient(link, cache=cache) if link else WeatherClient(cache=cache)


def make_prim_client() -> PrimClient:
    link = configured_servers().get("transport")
    local = {"cache": get_cache(), "session_factory": SessionLocal}
    return McpPrimClient(link, **local) if link else PrimClient(**local)


def make_places_client() -> PlacesClient:
    link = configured_servers().get("places")
    local = {"session_factory": SessionLocal, "cache": get_cache()}
    return McpPlacesClient(link, **local) if link else PlacesClient(**local)
