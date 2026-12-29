"""Run an MCP server over Streamable HTTP."""

from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings


def serve(server: MCPServer, *, service: str, port: int) -> None:
    """Listen for MCP requests on ``/mcp``, for the known host names only."""
    hosts = [f"{name}:{port}" for name in (service, "localhost", "127.0.0.1")]
    server.run(
        "streamable-http",
        host="0.0.0.0",
        port=port,
        stateless_http=True,
        # Refuses DNS-rebinding requests from web pages.
        transport_security=TransportSecuritySettings(allowed_hosts=hosts),
    )
