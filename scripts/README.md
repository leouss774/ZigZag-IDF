# Scripts

Utilitaires de développement, de seed et de gestion de la base.

- `init_postgres.sql` : active les extensions `postgis` et `vector` au démarrage du conteneur PostgreSQL.
- `ingest_all.py` : CLI d'ingestion, déduplication, enrichissement et insertion dans PostgreSQL/PostGIS (`--seed`, `--datatourisme`, `--osm`, `--gtfs-download`, `--gtfs-file`, `--dry-run`).

## Pour l'équipe (zéro installation locale requise)

1. Copier `.env.example` vers `.env` et renseigner les clés API si disponibles.
2. Lancer `make up` : Docker construit les images, lance PostgreSQL/PostGIS + Redis, exécute `alembic upgrade head`, charge les seeds (`--seed`) via `db-init`, puis démarre l'API sur `http://localhost:8000/docs`.
3. Commandes optionnelles :
   - `make ingest` : ingère DATAtourisme + OpenStreetMap dans PostGIS.
   - `make ingest-gtfs` : télécharge et importe l'archive GTFS IDFM.
   - `make docker-test` : exécute `pytest` dans le conteneur `api`.
