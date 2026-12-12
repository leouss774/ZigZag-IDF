# Données

Documenter ici les sources, les licences, la date d'acquisition et les transformations appliquées aux données. Ne pas ajouter de données sans vérifier leurs conditions de réutilisation.

## Sources autorisées et licences

| Source | Périmètre | Licence | Mode d'acquisition |
|---|---|---|---|
| **DATAtourisme** (`api.datatourisme.fr/v1`) | POI touristiques et culturels IDF (75, 77, 78, 91, 92, 93, 94, 95) | Licence Ouverte / Open Licence 2.0 | API REST (`X-API-Key`) ou export JSON-LD |
| **OpenStreetMap** (`overpass-api.de`) | POI, restauration, parcs, tags `diet:*`, `wheelchair`, `opening_hours` | ODbL 1.0 (OpenStreetMap contributors) | Overpass API par département |
| **IDFM GTFS** (`data.iledefrance-mobilites.fr`) | Arrêts, lignes, trajets, horaires théoriques, accessibilité PMR | Licence Ouverte / Open Licence 2.0 | Archive ZIP GTFS |
| **IDFM PRIM** (`prim.iledefrance-mobilites.fr`) | Itinéraires multimodaux Navitia et perturbations temps réel | Licence PRIM / IDFM | API REST (`apikey`) avec cache Redis |
| **Paris Open Data** (`opendata.paris.fr`) | Événements culturels *Que faire à Paris* | Licence Ouverte / Open Licence 2.0 | Explore API v2.1 avec cache Redis |
| **OpenAgenda IDF** (`data.iledefrance.fr`) | Événements publics sur les 8 départements IDF | Licence Ouverte / Open Licence 2.0 | Explore API v2.1 avec cache Redis |
| **Open-Meteo** (`api.open-meteo.com`) | Prévisions météo journalières IDF (pluie / températures) | CC-BY 4.0 (données ouvertes) | API REST sans clé avec cache Redis |
| **Acceslibre** (`acceslibre.beta.gouv.fr`) | Accessibilité ERP (PMR, entrée, sanitaires) | Licence Ouverte / Open Licence 2.0 | API REST (`Api-Key`, optionnel) avec cache Redis |
| **Seeds locaux** (`data/seeds/idf_pois.json`) | Jeu minimal de 12 POI couvrant les 8 départements IDF | CC0-1.0 (jeu de test synthétique) | Statique dans le dépôt |

Chaque enregistrement persisté dans PostgreSQL/PostGIS conserve `source`, `source_id`, `sources_provenance`, `license` et `last_verified`.
