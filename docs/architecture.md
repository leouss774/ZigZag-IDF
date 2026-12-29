# Architecture

Zigzag IDF plans and adapts a day of sightseeing in Île-de-France. Details: [agents](agents.md), [communication](communication.md), [web services](web-services.md), [MCP](mcp.md), [simulation](simulation.md).

## The system

```mermaid
flowchart TB
    APP["Web app (React Native)"]
    subgraph API["API process (FastAPI)"]
        REST["REST /v1"]
        GRAPH["LangGraph: supervisor and agents"]
        CLIENT["MCP client"]
        SOLVER["OR-Tools optimizer"]
    end
    subgraph MCP["MCP servers"]
        W["weather :8101"]
        T["transport :8102"]
        P["places :8103"]
    end
    DB[("PostgreSQL + PostGIS + pgvector")]
    CACHE[("Redis cache")]
    EXT["Open-Meteo, IDFM PRIM, open data"]
    LLM["LLM (narrative only, optional)"]

    APP -->|"HTTP + JSON, API key"| REST
    REST --> GRAPH
    GRAPH --> SOLVER
    GRAPH --> CLIENT
    CLIENT -->|"JSON-RPC over HTTP"| W
    CLIENT -->|"JSON-RPC over HTTP"| T
    CLIENT -->|"JSON-RPC over HTTP"| P
    W --> EXT
    T --> EXT
    P --> EXT
    P --> DB
    T --> DB
    REST --> DB
    W --> CACHE
    T --> CACHE
    P --> CACHE
    GRAPH -.-> LLM
```

## The main graph

Green boxes are agents. Grey boxes are tools: they fetch or convert data and decide nothing.

```mermaid
flowchart TB
    S{"Supervisor: which intent?"}
    S -->|onboarding| ON["Profile agent: questionnaire"]
    S -->|discover| SW["Profile agent: swipes, then card deck"]
    S -->|plan| IN["Trip intake"]
    S -->|live| TR2["Transport and context"]

    IN --> SE["Search places, meals, events"]
    SE --> G["Constraint Guardian"]
    G --> R["Recommender"]
    R --> TR["Transport and context"]
    TR --> PL["Planner"]
    PL --> V["Validator"]
    V -->|accept| N["Narrator"]
    V -->|"reject (one repair)"| RP["Replanner"]
    RP --> V

    TR2 --> RP2["Replanner"]
    RP2 -->|agree and propose| V2["Validator"]
    RP2 -->|refuse| REP["Report to traveller"]
    V2 --> REP
    V2 -->|reject| RP2

    classDef agent fill:#E3F6F2,stroke:#00806D,color:#0B1F3A
    classDef tool fill:#EEF2F6,stroke:#64748B,color:#0B1F3A
    class ON,SW,G,R,PL,V,RP,RP2,V2 agent
    class S,IN,SE,TR,TR2,N,REP tool
```

The API runs the onboarding and discovery subgraphs directly for profiles and decks, and the whole main graph for plans and events.

## Planning a day

```mermaid
sequenceDiagram
    actor U as Traveller
    participant G as Guardian
    participant R as Recommender
    participant P as Planner
    participant V as Validator
    participant X as Replanner
    U->>G: request (keep this place)
    G-->>U: agree or refuse
    G->>R: inform (vetoed places)
    R->>P: inform (priorities)
    P->>V: propose (day)
    alt the day respects every rule
        V-->>P: accept-proposal
    else a rule is broken
        V-->>P: reject-proposal
        V->>X: request (repair)
        X-->>V: agree or refuse
        X->>V: propose (new day)
    end
```

The first two messages exist only when the traveller locks a place.

## Adapting during the day

```mermaid
sequenceDiagram
    actor U as Traveller
    participant X as Replanner
    participant V as Validator
    U->>X: request (rain, closure, delay, disruption)
    alt it can be done
        X-->>U: agree
        X->>V: propose (new day)
        V-->>X: accept-proposal
        X-->>U: inform (done)
    else it cannot
        X-->>U: refuse or not-understood
    end
```

## Choices

| Choice | Why | Rejected | Price |
|---|---|---|---|
| Specialised agents in a fixed graph | Testable, explainable, hard rules guaranteed | One LLM agent; free negotiation | Centralised control |
| Shared state for data, messages for decisions | Large data is shared once; a decision can be refused | Messages only; shared state only | Two mechanisms |
| Optimizer (OR-Tools) builds the day | Respects hours, budget and meals | An LLM writing the itinerary | Fixed 3 s search |
| Rules checked twice (Guardian, Validator) | Safety does not depend on a message | Trusting the search | Some repeated work |
| REST for the application | Standard, cacheable, simple clients | SOAP, GraphQL, gRPC | Client asks for updates |
| MCP for the agents' tools | One interface per data source | Direct calls only | One more network hop |
| One API service and three tool servers | Enough for the size of the project | Full microservices | The API is one unit to deploy |

## Data

PostgreSQL holds places (with PostGIS for distance and pgvector for similarity), public transport stops, profiles, swipes and plans. A saved plan keeps what replanning needs: candidates, scores, travel times, locks, exclusions and messages. Redis caches external answers.
