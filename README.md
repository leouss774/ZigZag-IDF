# Multi-Agent Tourist Assistant for Île-de-France

Foundation for an application that helps users discover activities and plan outings in Île-de-France. The repository separates shared contracts, the API, agents, optimization, personalization, and the client.

## Prerequisites

- Docker and Docker Compose
- Python 3.11 or later for local development

## Getting started

1. Copy `.env.example` to `.env` and adjust local values.
2. Run `make up`.
3. Open the interactive API documentation at `http://localhost:8000/docs`. Click **Authorize** and enter the API key (`zigzag-demo-key` unless `API_KEY` is set).
4. For the demo screen, run `docker compose --profile frontend up -d` and open `http://localhost:8081/?screen=simulation` (see [Simulation and KPIs](docs/simulation.md)).

Available commands: `make help`, `make up`, `make down`, `make test`, and `make lint`.

## Repository structure

- `backend/`: FastAPI application, data access, and application logic.
- `shared/`: contracts and constants exchanged between components.
- `agents/`: LangGraph orchestration and agent integrations.
- `optimization/`: itinerary optimization independent of LLMs.
- `personalization/`: profiling, affinity, and preference learning.
- `frontend/`: client application.
- `docs/`: project specification, architecture, decisions, and API contract.

External integrations require values configured in `.env`. Never commit secrets to the repository.
