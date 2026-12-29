"""MCP server: weather forecast (Open-Meteo)."""

from datetime import date

from mcp.server import MCPServer

from agents.mcp_servers.common import serve
from agents.tools.weather_client import WeatherClient, WeatherSnapshot
from backend.app.core.cache import get_cache

PORT = 8101


def create_server(client: WeatherClient) -> MCPServer:
    server = MCPServer("zigzag-weather")

    @server.tool()
    async def get_daily_forecast(
        latitude: float, longitude: float, target_date: str | None = None
    ) -> WeatherSnapshot:
        """Daily weather forecast for a point in Ile-de-France (date as YYYY-MM-DD)."""
        day = date.fromisoformat(target_date) if target_date else None
        return await client.get_daily_forecast(
            latitude=latitude, longitude=longitude, target_date=day
        )

    return server


if __name__ == "__main__":
    serve(create_server(WeatherClient(cache=get_cache())), service="mcp-weather", port=PORT)
