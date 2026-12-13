# Architecture

## Overview

```mermaid
flowchart LR
    Client[Frontend] --> API[FastAPI]
    API --> Shared[Shared contracts]
    API --> Graph[LangGraph orchestration]
    Graph --> Agents[Domain agents]
    Agents --> Tools[External integrations]
    Graph --> Optimizer[OR-Tools optimizer]
    API --> Postgres[(PostgreSQL / PostGIS)]
    Graph --> Redis[(Redis / checkpoints)]
```

The backend exposes the HTTP contract and hosts application services. Agents orchestrate tasks that require reasoning or external integrations. Optimization and personalization remain domain modules independent of LLMs. Models and schemas in `shared/` define the contract boundary between components.

## Data and execution

- PostgreSQL with PostGIS stores persistent and geographic data.
- Redis is intended for caching and fast checkpoint persistence.
- Secrets and deployment settings are injected through environment variables.
- The frontend consumes the OpenAPI contract exposed by FastAPI.

## Decisions

Record significant architectural decisions individually in `adr/`.
