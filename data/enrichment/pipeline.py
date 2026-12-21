"""End-to-end deterministic POI enrichment pipeline."""

from __future__ import annotations

from collections.abc import Sequence

from data.enrichment.categories import classify_poi
from data.enrichment.dietary import enrich_dietary_and_accessibility
from data.enrichment.embeddings import compute_poi_embedding
from data.enrichment.feature_tags import derive_feature_tags
from data.enrichment.opening_hours import normalize_opening_hours
from data.enrichment.traits import compute_trait_vector
from data.models import EnrichedPOI, NormalizedPOI


def enrich_poi(poi: NormalizedPOI) -> EnrichedPOI:
    """Enrich a NormalizedPOI with canonical category, hours, dietary/PMR, traits, and vector."""
    category, subcategory, indoor, duration_min, price_tier = classify_poi(poi)
    dietary_tags, accessibility = enrich_dietary_and_accessibility(poi)
    traits = compute_trait_vector(poi, category=category, price_tier=price_tier)
    opening_hours = normalize_opening_hours(poi.opening_hours_raw, poi.opening_hours)

    enriched_tags = list(dict.fromkeys([*poi.tags, category]))
    if indoor is True and "indoor" not in enriched_tags:
        enriched_tags.append("indoor")
    elif indoor is False and "outdoor" not in enriched_tags:
        enriched_tags.append("outdoor")
    if accessibility.get("pmr") is True and "pmr" not in enriched_tags:
        enriched_tags.append("pmr")
    for feature_tag in derive_feature_tags(poi, category=category, accessibility=accessibility):
        if feature_tag not in enriched_tags:
            enriched_tags.append(feature_tag)

    enriched = EnrichedPOI(
        id=poi.id,
        name=poi.name,
        category=category,
        subcategory=subcategory,
        description=poi.description,
        image_url=poi.image_url,
        latitude=poi.latitude,
        longitude=poi.longitude,
        address=poi.address,
        postal_code=poi.postal_code,
        city=poi.city,
        department=poi.department,
        opening_hours_raw=poi.opening_hours_raw,
        opening_hours=opening_hours,
        typical_duration_min=duration_min,
        price_eur=poi.price_eur,
        price_tier=price_tier,
        indoor=indoor,
        tags=enriched_tags,
        dietary_tags=dietary_tags,
        accessibility=accessibility,
        traits=traits,
        source=poi.source,
        source_id=poi.source_id,
        sources_provenance=poi.sources_provenance,
        license=poi.license,
        last_verified=poi.last_verified,
    )
    return enriched.model_copy(update={"embedding": compute_poi_embedding(enriched)})


def enrich_pois(pois: Sequence[NormalizedPOI]) -> list[EnrichedPOI]:
    """Enrich a sequence of NormalizedPOIs."""
    return [enrich_poi(poi) for poi in pois]
