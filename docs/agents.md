# Agents

This describes the code as it is. It follows the method of MAS chapter 1: PEAS first, then agent type, then architecture.

## Environment

| Property | Value | Why |
|---|---|---|
| Observable | Partially | Tastes are guessed from answers and swipes; data sources are incomplete |
| Agents | Multi | Several agents, and a traveller who acts on the result |
| Deterministic | Stochastic | Weather, closures and delays change the outcome |
| Episodic | Sequential | Swipes change the profile, which changes later plans |
| Static | Dynamic | The world changes during the day, hence replanning |
| Discrete | Mixed | Choosing places is discrete; time and position are continuous |

## What is an agent here, and what is not

"Agenthood is a modelling decision." A component is an agent when it takes a decision of its own towards an objective. A component that only fetches or converts data is a tool.

### Agents

| Agent | Code | Type | P (performance) | E (environment) | A (actions) | S (sensors) |
|---|---|---|---|---|---|---|
| Profile | `nodes/profiler.py`, `nodes/feedback_learner.py` | Model-based, learning | Positive swipe rate | Traveller | Update trait scores | Answers, swipes |
| Recommender | `nodes/ranking.py` | Utility-based | Precision of the first places | Candidate places, profile | Order places, set priorities | Profile, place tags, distance |
| Constraint Guardian | `nodes/constraint_guardian.py` | Simple reflex | No forbidden place gets through | Candidate places, trip rules | Veto with a reason | Diet, access, price, dislikes |
| Planner | `nodes/optimizer.py` | Goal and utility-based | Value of the places visited, little waiting | Places, hours, travel times | Build the day | Priorities, travel matrix, rain |
| Validator | `nodes/validator.py` | Simple reflex | No invalid plan shown as valid | The proposed plan | Accept, or reject named places | Plan steps and rules |
| Replanner | `nodes/replanner.py` | Model-based, goal-based | A feasible day after a change | The running day | Drop places, shift, rebuild | Live event, validator feedback |

### Tools and components that are not agents

| Component | Why it is not an agent |
|---|---|
| Supervisor (`graph/supervisor.py`) | Fixed routing on an explicit intent. It is the organisation, not a decision maker |
| Trip Intake (`nodes/trip_intake.py`) | Validates and completes the request |
| Place, dining and event search (`nodes/discovery.py`) | Queries, served as [MCP tools](mcp.md) |
| Transport and Context (`nodes/transport.py`, `nodes/context.py`) | Sensors: travel times and weather |
| Card Composer (`nodes/card_composer.py`) | Fills templates |
| Narrator (`nodes/narrator.py`) | One LLM call that rewrites a validated plan; no tools, no loop |

## Why this architecture

The system is **hybrid**: rules that must never be broken (Guardian, Validator) sit beside a deliberative part that plans (Planner, Replanner).

| Rejected | Why |
|---|---|
| Purely reactive | It cannot plan a day or trade one place against another |
| Purely deliberative | A hard rule must not depend on the planner's score |
| One large LLM agent | No guarantee on diet, access or opening hours |
| BDI | Not implemented. The Replanner is close to it (beliefs: context; intention: current plan), but has no explicit desires or commitment strategy |

## Organisation (A, E, I, O)

- **Agents:** the six above.
- **Environment:** traveller, places, opening hours, transport, weather, events.
- **Interactions:** a shared state (blackboard) for data, and messages between agents for decisions. See [communication.md](communication.md).
- **Organisation:** centralised. A LangGraph graph fixes the order.

Plan path: Supervisor → Intake → Search → Guardian → Recommender → Transport → Context → Planner → Validator (→ Replanner → Validator) → Narrator.

## Limits to state honestly

- Control is centralised and sequential, so two of the four multi-agent properties of chapter 1 (no global control, asynchronous computation) are not met.
- Messages travel inside one process; the graph still decides who runs next.
- The search tools already filter diet and access, so on the search path the Guardian is a second line of defence and rarely has something to veto.
- Events without published sessions are assumed open all day.
- Transport disruptions from PRIM are reported but not mapped to legs; a disruption in a scenario slows every leg longer than 15 minutes.
