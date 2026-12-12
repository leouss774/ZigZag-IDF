# Ingestion

Pipelines d'import des sources de données autorisées :

- `datatourisme.py` : client asynchrone `GET /v1/catalog` (filtre départemental INSEE IDF) et import de fichiers JSON/JSON-LD/ZIP.
- `osm.py` : requêtes Overpass API par département (`FR-75` à `FR-95`) et lecteur JSON hors-ligne.
- `deduplicator.py` : fusion spatiale (`<= 75 m`) et textuelle entre DATAtourisme et OSM en conservant la provenance des deux sources.
- `gtfs.py` : téléchargement et import par lots de l'archive GTFS IDFM vers `gtfs_stops`, `gtfs_routes`, `gtfs_trips`, `gtfs_stop_times`, `gtfs_calendar` et `gtfs_calendar_dates`.

Exécution CLI : `python -m scripts.ingest_all --seed --datatourisme --osm`.
