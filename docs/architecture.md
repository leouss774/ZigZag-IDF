# Architecture

## Vue d'ensemble

```mermaid
flowchart LR
    Client[Frontend] --> API[API FastAPI]
    API --> Shared[Contrats partagés]
    API --> Graph[Orchestration LangGraph]
    Graph --> Agents[Agents métier]
    Agents --> Tools[Intégrations externes]
    Graph --> Optimizer[Optimisation OR-Tools]
    API --> Postgres[(PostgreSQL / PostGIS)]
    Graph --> Redis[(Redis / checkpoints)]
```

Le backend expose le contrat HTTP et porte les services applicatifs. Les agents orchestrent les tâches qui nécessitent du raisonnement ou des intégrations. L'optimisation et la personnalisation restent des modules métier indépendants des LLM. Les modèles et schémas de `shared/` constituent la frontière contractuelle entre ces composants.

## Données et exécution

- PostgreSQL avec PostGIS héberge les données persistantes et géographiques.
- Redis est réservé au cache et à la persistance rapide des checkpoints.
- Les secrets et paramètres de déploiement sont injectés par variables d'environnement.
- Le frontend consomme le contrat OpenAPI exposé par FastAPI.

## Décisions

Les décisions structurantes sont consignées individuellement dans `adr/`.
