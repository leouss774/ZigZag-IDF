# Defence guide

4 January 2027, online. Web Services Programming and Multi-Agent Systems. 10 min presentation, 5 min demo, 15 min questions.

Diagrams: [architecture.md](architecture.md), as images in [diagrams/](diagrams/). Results: [simulation.md](simulation.md).

## 1. Presentation (10 minutes)

| # | Time | Slide | Say |
|---|---|---|---|
| 1 | 1 min | Problem | A visitor in Île-de-France must choose among about 20,000 places. A good day depends on tastes, opening hours, travel, budget, diet, access and weather, and it changes during the day |
| 2 | 1 min | What we built | It learns tastes, plans one day, adapts it live. Out of scope: booking, payment, several days |
| 3 | 2 min | Architecture | The system diagram: app → REST API → agents → MCP servers → data |
| 4 | 1.5 min | Web services | REST for the application, JSON-RPC (MCP) for the agents' tools. Resources, verbs, status codes, API key, one error format, OpenAPI |
| 5 | 1 min | Environment | Six properties. Hardest: partially observable and dynamic |
| 6 | 1.5 min | Agents | Six agents, their type, and what is deliberately not an agent |
| 7 | 1 min | Communication | Shared state for data, FIPA-style messages for decisions; a sequence diagram |
| 8 | 1 min | KPIs and insights | The KPI table, 0 violations over 28 runs, the price of hard rules |

End with one limit you would fix next: control is centralised.

## 2. Demo (5 minutes)

**Before recording or presenting**

```powershell
docker compose --profile frontend up -d --build
```

Open `http://localhost:8081/?screen=simulation` and `http://localhost:8000/docs` (**Authorize**: `zigzag-demo-key`). Run each scenario once so data is cached.

| Time | Do | Say | Look at |
|---|---|---|---|
| 1 min | Sofia, **I insist on a place** | "I ask to keep a place. The Guardian refuses: its accessibility is not verified. A message is a request, not an order" | The REFUSE line, places vetoed |
| 1 min | Sofia, **It rains** | "The Replanner agrees, rebuilds, proposes; the Validator accepts" | Outdoor visits 2 → 0, the conversation |
| 1 min | Hiroshi & Aiko, **Tight budget** | "I change one input and the KPIs move" | Cost 22 € → 0 €, one veto |
| 1 min | Sofia, **Transport disruption** | "Trips take twice as long, so the day changes" | Travel time about 65 → 79 min |
| 1 min | In `/docs`: `GET /v1/mcp/tools` | "The agents' tools are announced by three MCP servers" | Tool names and schemas |

Figures come from open data and can differ slightly. Say what you see.

**If asked to go further** (in `/docs`)

1. `POST /v1/plans` with `{"trip_config": {"date": "2027-01-09", "search_radius_m": 4000}}` → 201 and a `Location` header.
2. `POST /v1/plans/{plan_id}/events` with `{"type": "closure", "poi_id": "unknown"}` → 409, the Replanner refuses.
3. `GET /v1/plans/{plan_id}/messages?format=text` → the conversation.
4. Call `/v1/plans` without authorising → 401 in Problem Details format.
5. `docker compose logs mcp-places --tail 10` → the MCP requests.

## 3. Questions on multi-agent systems

### Theory

**What is an agent?**
Something situated in an environment that perceives it and acts on it, autonomously, towards objectives.

**Weak and strong notion of agency?**
Weak: autonomy, reactivity, pro-activeness, social ability. Strong adds mental states: beliefs, knowledge, desires, intentions, obligations.

**Agent or object?**
"Objects do it for free; agents do it because they want to." A method call always runs. A request can be refused. An agent encapsulates the decision to act.

**What is PEAS?**
Performance measure, Environment, Actuators, Sensors. Written before choosing the architecture.

**The six properties of an environment?**
Observable, single or multi-agent, deterministic, episodic, static, discrete.

**What is a rational agent?**
It chooses the action expected to maximise its performance measure, given what it has perceived and what it knows. Rational is not omniscient.

**Bounded rationality, satisficing?**
Perfect rationality is impossible in practice. Satisficing: search until good enough, then stop.

**The five agent programs?**
Simple reflex, model-based reflex, goal-based, utility-based, learning.

**The architectures?**
Reactive (perceive, act: subsumption), deliberative (model and plan: STRIPS), BDI (beliefs, desires, intentions, commitment), hybrid (layers: TouringMachines, InteRRaP), learning and LLM agents (ReAct).

**What makes a system multi-agent?** (Jennings, Sycara, Wooldridge)
Limited viewpoint, no global control, decentralised data, asynchronous computation.

**Demazeau's vowels?**
Agents, Environment, Interactions, Organisation, later User.

**Emergence and self-organisation?**
Emergence: something new at group level that no individual has. Self-organisation: order built from inside, without external control. They are different.

**Direct and indirect communication?**
Indirect goes through the environment: perception, signals, stigmergy, blackboard. Direct is a message: unicast, broadcast, publish/subscribe.

**What is a speech act?**
Saying is doing. Locution (words), illocution (act), perlocution (effect). Searle: assertive, directive, commissive, expressive, declaration.

**What is in a FIPA ACL message?**
Performative, sender, receiver, content, language, ontology, protocol, conversation id, reply-with or reply-by.

**What is an ontology?**
The shared vocabulary that gives a content the same meaning to both sides.

**FIPA-Request?**
`request` → `refuse` or `agree` → `inform` done or `failure`.

### On our project

**Your PEAS?**
P: valid day, no rule broken, match with tastes, little travel, fast answer. E: traveller, places, hours, transport, weather, events. A: cards, a day plan, changes to it, explanations. S: answers, swipes, trip settings, place, weather and transport data.

**Classify your environment.**
Partially observable (tastes are guessed, data is incomplete), multi-agent, stochastic (weather, closures), sequential (swipes change later plans), dynamic, mixed discrete and continuous.

**Which agents, and of which type?**

| Agent | Type | Task |
|---|---|---|
| Profile | Model-based, learning | Keep and update a model of tastes |
| Recommender | Utility-based | Order places by affinity |
| Guardian | Simple reflex | Maintenance: never let a forbidden place through |
| Planner | Goal and utility-based | Achievement: build the best day |
| Validator | Simple reflex | Maintenance: never show an invalid day as valid |
| Replanner | Model-based, goal-based | Keep the day feasible after a change |

**Why are search, weather and transport not agents?**
They take no decision towards an objective: they are tools. "Agenthood is a modelling decision", and a classic pitfall is seeing agents everywhere.

**Why several agents and not one?**
Different tasks and types: a rule must not be traded against a preference. It is modular and testable. One LLM agent would give no guarantee on diet or access.

**Which architecture?**
Hybrid in the sense that rule-based checks sit beside a deliberative planner. It is not a layered architecture like InteRRaP: say so.

**Why not BDI?**
The Replanner is close (beliefs: context; intention: the current plan), but we have no explicit desires or commitment strategy. It reconsiders only when an event arrives or the Validator rejects.

**Why not purely reactive, or purely deliberative?**
Reactive cannot plan a day. With only deliberation, a hard rule would depend on the planner's score, and planning is too slow for simple vetoes.

**How does the Recommender compute utility?**
A weighted mean of the traveller's scores on the traits linked to the place's tags, weighted by tag relevance and by confidence, pulled towards 0.5 so that one tag cannot give an extreme value. Close scores are separated by distance.

**How does it learn?**
A questionnaire gives six trait scores. Each swipe moves the traits linked to the place by 0.05 × the tag weight, up or down. No LLM is retrained. It is not reinforcement learning.

**How does the Planner work?**
An orienteering problem with time windows: visit the most valuable places within the day, with opening hours, budget and one meal per slot. The solver searches for 3 seconds and returns the best found: satisficing, not proven optimal.

**How do agents communicate?**
Two ways. Places, travel times and the plan are in the shared state: a blackboard. Vetoes, priorities, proposals and refusals are unicast messages after FIPA ACL.

**Why not broadcast or publish/subscribe?**
Receivers are few and known. Broadcast sends useless messages; subscription adds a mechanism for nothing.

**How do they coordinate?**
By the organisation (the graph fixes the order), by protocols (request, propose and accept or reject), and by a bounded repair: one request, then the result is reported.

**Is there negotiation?**
No. No task has several agents competing for it. A Contract Net (call for proposals, bids, award) would fit if, for example, several planners proposed days.

**What if a message is lost?**
It cannot be inside one process, so there is no `reply-by` deadline. As separate services we would need one. Safety never depends on a message: the Validator re-checks the plan itself.

**Is it really multi-agent?**
Partly. Limited viewpoint and separate responsibilities: yes. No global control and asynchrony: no. It is a centralised, sequential multi-agent system, chosen for predictability.

**Is there emergence or self-organisation?**
No. The order is designed. We do not claim it.

**Where is the LLM?**
Only to reword a validated plan and explain a replan. Without a key, a fixed text is used. It chooses no place and no tool.

## 4. Questions on web services

### Theory

**What is an API? A web service?**
An API is a contract to use a piece of software. A web service is an API offered over a network with web protocols. Every web service is an API; a library's API is not a web service.

**Types of API?**
By audience: public, partner, private, composite. By style: REST, SOAP, RPC (JSON-RPC, gRPC), GraphQL, event-driven (webhooks, WebSocket, SSE).

**The REST constraints?**
Client-server, stateless, cacheable, uniform interface, layered system, code on demand (optional).

**Richardson levels?**
0: one URL, one verb. 1: resources. 2: HTTP verbs and status codes. 3: hypermedia links.

**Safe and idempotent?**
Safe changes nothing (GET). Idempotent has the same effect once or twice (GET, PUT, DELETE). POST is neither; PATCH is not guaranteed.

**PUT and PATCH?**
PUT replaces the resource. PATCH changes part of it.

**401, 403, 404, 409, 422?**
Not authenticated; authenticated but not allowed; not found; conflict with the current state; well-formed but invalid.

**SOAP against REST?**
SOAP: a protocol with XML envelopes, a WSDL contract and WS-* standards. REST: an architectural style, usually JSON over HTTP, using HTTP's own verbs and codes.

**GraphQL, gRPC?**
GraphQL: one endpoint, the client chooses the fields. gRPC: binary Protocol Buffers over HTTP/2, with streaming.

**API key, OAuth 2.0, JWT?**
A key identifies an application. OAuth 2.0 delegates access on behalf of a user. JWT is a signed token format that carries claims.

**What is CORS?**
The browser blocks a page from reading another origin's responses unless that server allows the origin. It protects the user; it is not authentication.

**What is MCP?**
An open protocol connecting AI applications to tools and data: host, client, server; tools, resources, prompts; JSON-RPC 2.0 over `stdio` or Streamable HTTP.

**MCP against function calling and against A2A?**
Function calling is how a model asks for a function; MCP is how the application discovers and calls it on a server. A2A is for agents talking to other agents; MCP is for agents using tools.

### On our project

**Is your API RESTful?**
Level 2: resources, verbs, status codes. Plans carry links, a first step to level 3. Caching is server-side only: no HTTP cache headers.

**Show the resources.**
`/v1/profiles`, `/v1/plans`, `/v1/plans/{id}/events`, `/v1/plans/{id}/messages`, `/v1/swipes`, `/v1/decks`, `/v1/journeys`.

**Why are events and simulations POSTs?**
An event is a new fact recorded on a plan. A simulation is a calculation with a structured input; nothing is stored.

**Why 409 when an agent refuses?**
The request is valid but cannot be applied to the plan's current state.

**How do you handle errors?**
One format, Problem Details (RFC 9457), with no internal detail on 500.

**How do you secure it?**
An `X-API-Key` compared in constant time, and a CORS allow list. It does not identify a user, and the web app exposes it. Production needs OAuth 2.0, HTTPS and rate limiting.

**How do you version?**
In the path. A breaking change would go to `/v2`.

**Synchronous or asynchronous?**
Synchronous: planning answers in a few seconds. With longer jobs we would return 202 and a status resource.

**Is it microservices?**
No. One API service, three tool servers sharing the codebase and the database. Calling it microservices would be wrong.

**Why MCP and not just functions?**
One interface per data source, discoverable at run time, reusable by another client. The price: a plan took about 5 to 7 s through MCP against about 4 s directly.

**Does your agent choose its tools?**
No, the code does. So it is not a ReAct agent.

**What happens if an MCP server or an external API is down?**
The client calls the source directly and reports it in `errors`. Weather and transport also fall back to cached or estimated values, marked as such.

## 5. Practical questions: where to look

| "Show me…" | Open |
|---|---|
| The routing | `agents/graph/supervisor.py` |
| The graph | `agents/graph/main_graph.py` |
| A refusal | `agents/nodes/constraint_guardian.py`, `agents/nodes/replanner.py` |
| The message format | `shared/messaging.py` |
| The optimizer | `optimization/toptw.py` |
| The recommender | `personalization/affinity.py` |
| A REST route | `backend/app/api/plan.py` |
| Authentication, errors | `backend/app/api/security.py`, `errors.py` |
| An MCP server and client | `agents/mcp_servers/weather.py`, `agents/tools/mcp_client.py` |
| The simulation | `evaluation/simulation.py` |
| Add a performative | `Performative` in `shared/messaging.py` |
| Add a tool | A `@server.tool` function in the MCP server, then a method in the client |
| Add a scenario | `SCENARIOS` in `evaluation/simulation.py`, and the screen's presets |

## 6. Say these honestly

- Control is centralised and sequential.
- No negotiation between agents.
- Simulated results only; NPS, swipe rate and accepted plans need real users.
- Most places publish no price, and an unknown price counts as free.
- Events without published times are assumed open all day.
- Without an IDFM key, travel times are estimates.
- The app identifies a client, not a user.

If you do not know an answer: say what the system does, and where you would check.
