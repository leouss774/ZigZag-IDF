"""MCP server: places (PostGIS) and dated events (open data)."""

from typing import Any

from mcp.server import MCPServer

from agents.mcp_servers.common import serve
from agents.tools.places_client import PlacesClient
from backend.app.core.cache import get_cache
from backend.app.db.session import SessionLocal

PORT = 8103


def create_server(client: PlacesClient) -> MCPServer:
    server = MCPServer("zigzag-places")

    @server.tool()
    def search_pois(
        latitude: float | None = None,
        longitude: float | None = None,
        radius_m: float = 3000.0,
        categories: list[str] | None = None,
        departments: list[str] | None = None,
        dietary_constraints: list[str] | None = None,
        require_pmr: bool = False,
        indoor_only: bool = False,
        limit: int = 50,
        prefer_images: bool = False,
    ) -> dict[str, Any]:
        """Places around a point, filtered by diet and accessibility."""
        return {
            "pois": client.search_pois(
                latitude=latitude,
                longitude=longitude,
                radius_m=radius_m,
                categories=categories,
                departments=departments,
                dietary_constraints=dietary_constraints,
                require_pmr=require_pmr,
                indoor_only=indoor_only,
                limit=limit,
                prefer_images=prefer_images,
            )
        }

    @server.tool()
    def search_pois_semantic(
        query_text: str,
        latitude: float | None = None,
        longitude: float | None = None,
        radius_m: float = 5000.0,
        categories: list[str] | None = None,
        dietary_constraints: list[str] | None = None,
        require_pmr: bool = False,
        indoor_only: bool = False,
        limit: int = 20,
    ) -> dict[str, Any]:
        """Places matching a free-text wish, by embedding similarity."""
        return {
            "pois": client.search_pois_semantic(
                query_text=query_text,
                latitude=latitude,
                longitude=longitude,
                radius_m=radius_m,
                categories=categories,
                dietary_constraints=dietary_constraints,
                require_pmr=require_pmr,
                indoor_only=indoor_only,
                limit=limit,
            )
        }

    @server.tool()
    async def fetch_paris_events(
        limit: int = 20,
        free_only: bool = False,
        pmr_only: bool = False,
        target_date: str | None = None,
    ) -> dict[str, Any]:
        """Events in Paris running on a date."""
        return await client.fetch_paris_events(
            limit=limit, free_only=free_only, pmr_only=pmr_only, target_date=target_date
        )

    @server.tool()
    async def fetch_idf_events(
        department: str | None = None, target_date: str | None = None, limit: int = 20
    ) -> dict[str, Any]:
        """Events in the other departments of Ile-de-France."""
        return await client.fetch_idf_events(
            department=department, target_date=target_date, limit=limit
        )

    return server


if __name__ == "__main__":
    places = PlacesClient(session_factory=SessionLocal, cache=get_cache())
    serve(create_server(places), service="mcp-places", port=PORT)
