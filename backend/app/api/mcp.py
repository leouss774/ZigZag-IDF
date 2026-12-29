"""Show the MCP servers the agents use, and the tools they announce."""

from typing import Any

from fastapi import APIRouter

from agents.tools.mcp_client import McpUnavailable, configured_servers

router = APIRouter(prefix="/mcp", tags=["mcp"])


@router.get("/tools")
async def list_mcp_tools() -> dict[str, Any]:
    """Ask each configured server for its tools, at call time."""
    servers: dict[str, Any] = {}
    for name, link in configured_servers().items():
        try:
            servers[name] = {"url": link.server, "tools": await link.list_tools()}
        except McpUnavailable as exc:
            servers[name] = {"url": link.server, "error": str(exc)}
    return {"servers": servers}
