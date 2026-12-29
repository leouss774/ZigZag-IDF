# MCP (Model Context Protocol)

MCP is an open protocol that lets an AI application use tools and data through one standard interface. It connects **agents to tools**. It is not how our agents talk to each other: that is [communication.md](communication.md).

## Roles

| MCP role | In this project |
|---|---|
| Host | The API process, where the agents run |
| Client | `agents/tools/mcp_client.py` |
| Server | Three containers in `agents/mcp_servers/` |

| Server | Port | Tools | Behind it |
|---|---|---|---|
| `mcp-weather` | 8101 | `get_daily_forecast` | Open-Meteo |
| `mcp-transport` | 8102 | `search_journey`, `get_line_disruptions` | IDFM PRIM, GTFS fallback |
| `mcp-places` | 8103 | `search_pois`, `search_pois_semantic`, `fetch_paris_events`, `fetch_idf_events` | PostGIS, open data |

## How a call works

- **Transport:** Streamable HTTP on `/mcp`. MCP also defines `stdio`, for a server run as a local subprocess.
- **Format:** JSON-RPC 2.0.
- **Exchange** (protocol version 2026-07-28, seen on the wire): `server/discover`, then `tools/call`. Earlier versions of MCP opened with an `initialize` handshake.
- **Discovery:** `tools/list` returns each tool's name, description and input schema (JSON Schema), so a client needs no prior knowledge of the server.

MCP servers can offer three things: **tools** (actions), **resources** (data to read) and **prompts** (templates). We offer tools only.

## See it

- `GET /v1/mcp/tools` asks the three servers for their tools.
- `docker compose logs mcp-weather` shows the requests received.
- `docker compose stop mcp-weather`, then plan a day: it still works, and the plan's `errors` say the server was bypassed.

## MCP and REST in this project

| | REST (our API) | MCP (our servers) |
|---|---|---|
| Caller | The application or a developer | An agent or AI application |
| Unit | Resource with a URL, and HTTP verbs | Tool with a name and arguments |
| Contract | OpenAPI file, read at build time | Tool list, asked at run time |
| Format | JSON over HTTP, status codes | JSON-RPC messages over HTTP or stdio |

## Why

One interface for every data source: a server can be replaced, or reused by another MCP client, without changing an agent. Rejected: direct calls only (each agent tied to each provider). The price is one more network hop and three more processes: a plan took about 5 to 7 s through MCP, against about 4 s with direct calls.

## Limits to state honestly

- The **code** chooses which tool to call. No LLM picks tools, so this is not a ReAct agent.
- No authentication (MCP supports OAuth). The ports are open to the local machine only, and host names are checked against DNS rebinding.
- A journey's departure time is not passed: the server plans from the current time.
- The LLM narrator and the database reads of the API (`/v1/recommendations`, plan storage) do not go through MCP.
- Without `MCP_*_URL` set (tests, CI), the agents call the sources directly.
