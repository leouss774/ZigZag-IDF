# Assistant touristique multi-agents Île-de-France

Socle d'une application d'aide à la découverte et à la planification de sorties en Île-de-France. Le dépôt sépare les contrats partagés, l'API, les agents, l'optimisation, la personnalisation et le client.

## Prérequis

- Docker et Docker Compose
- Python 3.11 ou supérieur pour le développement local

## Démarrage

1. Copier `.env.example` vers `.env` et adapter les valeurs locales.
2. Lancer `make up`.
3. Ouvrir la documentation interactive de l'API sur `http://localhost:8000/docs`.

Commandes disponibles : `make help`, `make up`, `make down`, `make test` et `make lint`.

## Organisation

- `backend/` : API FastAPI, accès aux données et logique applicative.
- `shared/` : contrats et constantes échangés entre les composants.
- `agents/` : orchestration LangGraph et intégrations des agents.
- `optimization/` : optimisation d'itinéraires indépendante des LLM.
- `personalization/` : profilage, affinités et apprentissage.
- `frontend/` : application cliente.
- `docs/` : cahier des charges, architecture, décisions et contrat API.

Les intégrations externes nécessitent des variables définies dans `.env`. Ne jamais y enregistrer de secrets dans le dépôt.
