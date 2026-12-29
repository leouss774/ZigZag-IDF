# Web services

## Architectural styles used

| Style | Where | For whom |
|---|---|---|
| REST (HTTP + JSON) | Our API, `/v1` | The application and developers |
| RPC (JSON-RPC, through [MCP](mcp.md)) | Three tool servers | The agents |
| REST clients | Open-Meteo, IDFM PRIM, open data | Our tools |

## Resources

| Method and URI | Does | Success | Safe | Idempotent |
|---|---|---|---|---|
| `GET /v1/questionnaire` | Questions | 200 | yes | yes |
| `POST /v1/profiles` | Create a profile | 201 + `Location` | no | no |
| `GET /v1/profiles/{id}` | Read it | 200 | yes | yes |
| `PUT /v1/profiles/{id}/questionnaire` | Replace the answers | 200 | no | yes |
| `POST /v1/decks` | Compose a card deck (nothing stored) | 200 | yes | yes |
| `POST /v1/swipes` | Record a swipe | 200 | no | yes, by `event_id` |
| `POST /v1/plans` | Plan a day | 201 + `Location` | no | no |
| `GET /v1/plans`, `GET /v1/plans/{id}` | Read plans | 200 | yes | yes |
| `PATCH /v1/plans/{id}` | Lock or exclude places | 200 | no | yes |
| `DELETE /v1/plans/{id}` | Delete | 204 | no | yes |
| `POST /v1/plans/{id}/events` | Report rain, closure, delay, disruption | 200 | no | no |
| `GET /v1/plans/{id}/messages` | Agents' messages | 200 | yes | yes |
| `GET /v1/plans/{id}/export.ics`, `export.json` | Representations of the plan | 200 | yes | yes |
| `GET /v1/recommendations` | What to do in the next hours | 200 | yes | yes |
| `GET /v1/journeys`, `/v1/disruptions`, `/v1/stops` | Transport | 200 | yes | yes |
| `GET /v1/mcp/tools` | Tools announced by the MCP servers | 200 | yes | yes |
| `POST /v1/simulations` | Run a simulation (nothing stored) | 200 | yes | yes |

Safe: does not change anything. Idempotent: sending it twice has the same effect as once.

`POST /v1/decks` is a POST because the trip settings are a structured body.

## The REST constraints

| Constraint | How |
|---|---|
| Client-server | The React Native app and the API are separate |
| Stateless | Each request carries its key and identifiers; no server session |
| Cacheable | **Partly:** Redis caches on the server; no HTTP cache headers |
| Uniform interface | Resources named by URIs, HTTP verbs, status codes, one error format |
| Layered | API, agents, MCP servers, data |
| Code on demand | Not used (optional) |

**Richardson maturity:** level 2 (resources, verbs, status codes). Plans also carry `links`, a first step towards level 3 (hypermedia).

## Security

- `X-API-Key` header on every `/v1` route, compared in constant time; `/health` is open. In Swagger (`/docs`), use **Authorize**.
- CORS allows only the known browser origins.
- A key identifies a client application, **not a user**: anyone holding it can read any profile or plan. Real users would need OAuth 2.0 / OpenID Connect.
- The web app carries the key in its bundle, so it is not a secret there.
- No HTTPS locally and no rate limiting.

## Errors

Problem Details (RFC 9457), `application/problem+json`: `type`, `title`, `status`, `detail`, `instance`, and `errors` for rejected fields.

| Code | When |
|---|---|
| 401 | Missing or wrong key |
| 404 | Unknown resource |
| 409 | Profile changed at the same time, or an agent refused the request |
| 422 | Request not valid |
| 500 | Unexpected error, without internal detail |

## Versioning and contract

The version is in the path (`/v1`). The contract is [OpenAPI](api/openapi.yaml), generated from the code; the app's types are generated from it.

## Styles not used

| Style | What it is | Why not here |
|---|---|---|
| SOAP | XML envelopes, WSDL contract, WS-* standards | Heavy; suits formal enterprise exchange |
| GraphQL | The client chooses the fields through one endpoint | Few, known screens; HTTP caching and status codes are harder |
| gRPC | Binary Protocol Buffers over HTTP/2, streaming | Good between internal services; poorly supported by browsers |
| WebSocket / SSE | A connection for pushed updates | Would suit live disruptions; today the client asks |
