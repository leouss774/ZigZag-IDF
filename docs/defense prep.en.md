# Project Defense Preparation

This note summarizes the design choices to defend for the multi-agent tourist assistant for Île-de-France. It is based on the [project specification](../Cahier%20des%20charges%20%E2%80%93%20Assistant%20touristique%20multi-agents%20Île-de-France.pdf), [MAS — Chapter 2: Communication](../MAS_Chap2_Communication.pdf), and the [repository architecture](architecture.md).

> **Project status:** this describes the target design; it does not mean every component is already operational. The repository currently contains a scaffold and an initial `TripState`; the full graph, agents, integrations, and Redis persistence still need to be implemented and validated.

## 1. Problem and scope

The application acts as a personal tourist concierge: it learns a traveller's preferences, recommends activities to explore, then builds and adapts a realistic day plan using opening hours, travel, constraints, and context.

The specified scope covers Paris and the other seven Île-de-France departments. The specification excludes, among other things, trips outside Île-de-France, groups of more than six people, and booking or paying for tickets. Present these as scope boundaries, not as capabilities already delivered.

## 2. PEAS

| Element | Definition for this system |
|---|---|
| **P — Performance** | Recommendation relevance; strict constraint satisfaction; feasible itinerary and opening hours; reasonable travel time and distance; diversity of suggestions; card acceptance and user feedback; response time. Metrics and thresholds still need to be defined and measured. |
| **E — Environment** | Traveller or group, Île-de-France attractions and POIs, opening hours, transport, weather, events, and other external sources. The real world changes, and sources may be incomplete or out of date. |
| **A — Actuators** | Ask onboarding and trip-planning questions; display cards and explanations; record a swipe; propose an itinerary and transport options; report a change and present an updated plan. |
| **S — Sensors** | Questionnaire answers, preferences, trip configuration, swipes, and feedback; POI, opening-hours, transport, weather, and event data received from sources or integrated services. |

### Environment properties

| Property | Classification | Reason |
|---|---|---|
| Observability | Partially observable | The system does not fully know user preferences, local conditions, or how current every data source is. |
| Number of agents | Multi-actor environment; multi-agent software by design | Users and services have distinct roles. However, an API, database, or POI is not automatically an agent merely because the system uses it. |
| Determinism | Non-deterministic at system level | External data changes, users react, and LLM outputs can vary. Rules and the solver can still be deterministic for given inputs. |
| Temporal structure | Sequential | Questionnaire answers, swipes, recommendations, the plan, and feedback affect later steps. |
| Dynamics | Dynamic | Opening hours, weather, events, and transport conditions change over time. |
| Nature | Mixed | Activity choices are discrete, while locations, durations, and distances are numerical and may be continuous. |

**Oral-defense nuance:** having several agents in our software does not automatically make the entire environment a multi-agent system. The classification depends on the modelling boundary and which entities are considered autonomous.

## 3. Agent types and responsibilities

The classification depends on the task; not every component needs to be an LLM agent.

| Component | Chosen behaviour type | Why |
|---|---|---|
| **Profiler** | Model-based, with learning updates | Builds and updates a representation of user traits and preferences. |
| **Trip Intake** | Goal-directed and context-aware | Collects the information needed to configure a trip. |
| **Constraint Guardian** | Rule-based reactive checker | Checks explicit constraints; their enforcement should not rely on LLM-generated text alone. |
| **POI Discovery, Dining, Events, Transport, Context** | Specialized search and enrichment agents | Find candidates or useful information from the inputs and external services. |
| **Ranking** | Utility-based | Balances profile affinity, constraints, interest, diversity, and travel cost. |
| **Feedback Learner** | Learning component | Updates the profile from swipes and feedback; this does not imply retraining the LLM. |
| **Itinerary Optimizer** | Goal- and utility-based planning | Searches for a high-quality plan under constraints; optimization is delegated to a deterministic solver, not the LLM alone. |
| **Critic/Validator** | Verification component | Checks plan consistency and rule compliance before it is shown. |
| **Replanner** | Model-based, goal- and utility-directed | Revises the plan when a context change or constraint makes it unsuitable. |
| **Card Composer and Narrator** | Constrained content generation | Explain recommendations and narrate the plan using already selected and validated data. |

The **Supervisor** coordinates the workflow; it does not need to be an omniscient agent that makes every domain decision.

## 4. Selected architecture

### Controlled graph orchestration

The target design is **LangGraph with a Supervisor, subgraphs, and typed shared state**:

- Onboarding, trip setup, and discovery/swipes form the personalization workflows.
- Planning and Live form the itinerary-planning and replanning workflows.
- Nodes perform defined tasks and update the state; conditional edges choose the next step.
- Independent searches may run in parallel when dependencies and result-merging rules are defined.
- Schemas in `shared/` define the data and formats exchanged between components.

The repository's initial `TripState` is a scaffold. It must be made more precise (profile, trip configuration, POI, plan steps, errors, and merge rules) before it can serve as the complete contract.

### Hybrid architecture: meaning and limitation

The project combines LLMs for interpretation and writing, deterministic code for rules and optimization, and external integrations for data. It is reasonable to call this **hybrid in the sense that it combines techniques**. Do not present it as a classical layered reactive/BDI hybrid architecture: LangGraph alone does not implement that design.

### Why this choice?

- The graph makes workflow, branching, and responsibilities explicit and testable.
- Shared state coordinates components without requiring a network protocol between every node.
- Specialized agents are easier to evolve and test than one agent responsible for everything.
- Rules and the solver reduce the risk of generated output violating constraints.
- The Supervisor provides global control without requiring autonomous negotiation among all agents.

### Alternatives not selected

| Alternative | Why it is not the primary architecture |
|---|---|
| One reactive agent | Too short-sighted for personalization followed by a multi-step itinerary with trade-offs. |
| One all-powerful LLM | Hard to control and test; it cannot guarantee opening hours, constraint compliance, or correct optimization. |
| Fully decentralized negotiating agents | Adds coordination, failure modes, and observability requirements without a current need for autonomous negotiation. |
| Purely deterministic planning | Reliable for rules and optimization, but insufficient by itself for interpreting preferences and generating natural explanations. |
| Full BDI architecture | Explicit beliefs, desires, intentions, and commitment-revision rules are not established requirements. LangGraph does not provide BDI automatically. |

## 5. Communication between components

Chapter 2 distinguishes **direct messages** from **indirect communication through the environment**, including a shared blackboard. For this project, the primary choice is **shared state acting as a blackboard**, coordinated by the graph.

### Example flow

1. **Trip Intake** writes the date, group, budget, and constraints to the state.
2. **Constraint Guardian** reads the constraints; discovery agents use them to find candidates.
3. **Ranking** adds a ranking and factual reasons for the candidates.
4. **Itinerary Optimizer** reads the candidates and constraints to create a plan.
5. **Validator** checks the plan; if needed, the graph routes execution to **Replanner**.
6. **Narrator** reads the validated plan and presents it to the user.

Agents do not freely converse with one another: they read and update agreed fields, while the Supervisor controls the workflow.

### Communication characteristics

| Communication question | Target choice |
|---|---|
| **Addressing** | A node or subgraph is selected by graph transitions; state can also be read by multiple steps. |
| **Medium** | Structured LangGraph state (`TripState`) with shared typed contracts; not free-form prose exchanged between agents. |
| **Persistence** | Execution state for orchestration; persistent checkpoints can be configured if graph resumption is needed. Redis is considered for caching/checkpoints, not as the messaging protocol. |
| **Timing** | Graph-controlled transitions; network calls to providers are handled separately with explicit timeouts and errors. |
| **Reliability** | A state update does not guarantee external data is accurate. Validate results, handle failures, and never rely on LLM text alone for strict constraints. |
| **Range** | Data is available to authorized nodes in the graph, with logical separation by schema and workflow. |
| **Cost** | No additional LLM conversation is needed for every handoff; LLM and API calls remain the main external costs. |

A LangGraph transition that passes state resembles a **directed handoff controlled by the orchestrator**, but it is not a network message between autonomous agents or an ACL protocol. The design is therefore primarily indirect (blackboard), with explicit graph coordination.

### Semantics and protocols

- Use typed structures and stable identifiers for POIs, opening hours, constraints, and plan steps.
- Define units, time zones, required fields, provenance, and validation status to prevent inconsistent interpretations.
- The project does not currently need ACL performatives such as `request`, `agree`, or `inform` between nodes; node invocation and state updates are sufficient.
- If agents become autonomous services, define a proper request/response contract, errors, timeouts, authentication, versioning, and discovery mechanism.
- **A2A** is therefore unnecessary in the current architecture; it becomes relevant if agents are deployed independently and need to interoperate over a network.
- Places, weather, and transport clients are adapters to external sources, not communication channels between agents.

## 6. Multi-agent organization: A + E + I + O

- **A — Agents:** profiling, discovery, ranking, planning, validation, and narration agents.
- **E — Environment:** traveller, POIs, opening hours, transport, weather, events, and data providers.
- **I — Interactions:** structured shared state, graph transitions, tool calls, and user feedback.
- **O — Organization:** central Supervisor, workflow-specific subgraphs, and specialized nodes.

This centralized organization is chosen because the user journey must be coherent and verifiable. It is easier to control, but it creates a dependency on the Supervisor and on a well-defined shared state.

## 7. Evaluation criteria to propose

The specification's goals can be made measurable with metrics such as:

- proportion of plans that satisfy every strict constraint;
- recommendation relevance measured through swipes or test scenarios;
- opening-hours feasibility and source-data quality;
- travel duration and distance in generated itineraries;
- recommendation diversity and degree of personalization;
- latency, execution cost, and behaviour when a provider is unavailable.

Each metric needs a definition, test set, and target threshold; do not claim a result without measuring it.

## 8. Limitations and answers to difficult questions

**“Why not let the agents coordinate freely?”**  
The current need is a known, testable workflow, not negotiation between autonomous actors. The graph controls ordering and reduces ambiguity.

**“Doesn't shared state create coupling?”**  
Yes. Keep it a minimal, typed, versioned contract, with clear ownership of fields and explicit merge rules.

**“Why Redis?”**  
Redis is an option for caching and/or fast checkpoints. It is neither the durable POI database—that role is intended for PostgreSQL/PostGIS—nor the primary communication mechanism. Its actual integration still needs to be verified.

**“How do you prevent a hallucination from creating a bad itinerary?”**  
Ground generation in tool results, validate structured outputs, enforce constraints in deterministic code, and validate the plan before narrating it.

**“What is the main limitation of this architecture?”**  
It depends on external data that may be incomplete or out of date; it also adds LLM/API cost and latency. Data errors must be visible, and replanning loops must be bounded.

## 9. Short answer to memorize

> “Our environment is partially observable, sequential, and dynamic. We chose a centralized LangGraph workflow with specialized agents coordinated by a Supervisor and structured shared state acting as a blackboard. LLMs help interpret preferences and explain results, while rules and a solver check constraints and itineraries. This choice improves control and testability; its trade-offs are dependence on external data, model costs, and coupling that must be managed in the shared state.”
