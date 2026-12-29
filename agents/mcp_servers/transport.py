"""MCP server: journeys and disruptions (IDFM PRIM, GTFS fallback)."""

from typing import Any

from mcp.server import MCPServer

from agents.mcp_servers.common import serve
from agents.tools.prim_client import JourneyResult, PrimClient
from backend.app.core.cache import get_cache
from backend.app.db.session import SessionLocal

PORT = 8102


def create_server(client: PrimClient) -> MCPServer:
    server = MCPServer("zigzag-transport")

    @server.tool()
    async def search_journey(
        origin_lat: float,
        origin_lon: float,
        dest_lat: float,
        dest_lon: float,
        wheelchair: bool = False,
    ) -> JourneyResult:
        """Public transport journey between two points, with a flag if estimated."""
        return await client.search_journey(
            origin_lat=origin_lat,
            origin_lon=origin_lon,
            dest_lat=dest_lat,
            dest_lon=dest_lon,
            wheelchair=wheelchair,
        )

    @server.tool()
    async def get_line_disruptions(line_id: str | None = None) -> dict[str, Any]:
        """Current disruptions on the Ile-de-France network."""
        return await client.get_line_disruptions(line_id=line_id)

    return server


if __name__ == "__main__":
    prim = PrimClient(cache=get_cache(), session_factory=SessionLocal)
    serve(create_server(prim), service="mcp-transport", port=PORT)
