# Enrichissement

Annotation déterministe des POI normalisés (`data/enrichment/pipeline.py`) :

- `categories.py` : classification canonique (`museum`, `monument`, `park_garden`, `restaurant`, `cafe_bakery`, `bar_nightlife`, `market_shopping`, `viewpoint`, `activity`, `event_venue`), indicateur `indoor`, durée typique et tranche tarifaire.
- `dietary.py` : extraction stricte des tags alimentaires (`halal`, `kosher`, `vegetarian`, `vegan`, `no_pork`, `no_alcohol`, `gluten_free`, `lactose_free`) avec statut explicite `verified` / `false` / `unknown` (aucune déduction probabiliste pour `halal`/`kosher`) et accessibilité (`pmr`, `stroller`).
- `traits.py` : calcul du vecteur de traits sur 8 axes (`[0.0, 1.0]`).
