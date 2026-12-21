"""Spatial + fuzzy-name deduplication across DATAtourisme and OSM POIs."""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from collections.abc import Sequence
from difflib import SequenceMatcher

from agents.tools.geo_utils import haversine_meters
from data.models import NormalizedPOI

_STOPWORDS = {"le", "la", "les", "l", "du", "de", "des", "d", "au", "aux", "musee", "restaurant"}


def normalize_poi_name(name: str) -> str:
    """Lowercase, strip accents and punctuation, and remove common French prefixes."""
    decomposed = unicodedata.normalize("NFKD", name)
    ascii_only = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    tokens = re.findall(r"[a-z0-9]+", ascii_only.lower())
    filtered = [tok for tok in tokens if tok not in _STOPWORDS]
    return " ".join(filtered or tokens)


def _merge_pair(primary: NormalizedPOI, secondary: NormalizedPOI) -> NormalizedPOI:
    """Merge two duplicate POIs, keeping primary identity and combining rich metadata."""
    # Prefer DATAtourisme as primary for curated tourist info, while preserving OSM dietary/wheelchair tags.
    if primary.source != "datatourisme" and secondary.source == "datatourisme":
        primary, secondary = secondary, primary

    merged_tags = list(dict.fromkeys([*primary.tags, *secondary.tags]))
    merged_raw_types = list(dict.fromkeys([*primary.raw_types, *secondary.raw_types]))
    merged_raw_tags = {**secondary.raw_tags, **primary.raw_tags}
    for key, val in secondary.raw_tags.items():
        if key.startswith("diet:") or key in {"wheelchair", "stroller", "cuisine", "indoor"}:
            merged_raw_tags.setdefault(key, val)

    merged_provenance = {**secondary.sources_provenance, **primary.sources_provenance}
    licenses = " + ".join(
        dict.fromkeys(lic for lic in (primary.license, secondary.license) if lic)
    )

    return primary.model_copy(
        update={
            "source": "merged" if primary.source != secondary.source else primary.source,
            "raw_types": merged_raw_types,
            "raw_tags": merged_raw_tags,
            "tags": merged_tags,
            "description": primary.description or secondary.description,
            "image_url": primary.image_url or secondary.image_url,
            "address": primary.address or secondary.address,
            "postal_code": primary.postal_code or secondary.postal_code,
            "city": primary.city or secondary.city,
            "department": primary.department or secondary.department,
            "opening_hours_raw": primary.opening_hours_raw or secondary.opening_hours_raw,
            "opening_hours": primary.opening_hours or secondary.opening_hours,
            "price_eur": primary.price_eur if primary.price_eur is not None else secondary.price_eur,
            "indoor": primary.indoor if primary.indoor is not None else secondary.indoor,
            "sources_provenance": merged_provenance,
            "license": licenses or primary.license,
            "last_verified": max(primary.last_verified, secondary.last_verified),
        }
    )


def deduplicate_pois(
    pois: Sequence[NormalizedPOI],
    *,
    distance_threshold_m: float = 75.0,
    name_similarity_threshold: float = 0.78,
) -> list[NormalizedPOI]:
    """Merge duplicate POIs across sources using spatial grid hashing + name similarity."""
    if not pois:
        return []

    grid: dict[tuple[int, int], list[int]] = defaultdict(list)
    merged: list[NormalizedPOI] = []
    norm_names: list[str] = []

    for candidate in pois:
        cell_lat = int(candidate.latitude * 1000)
        cell_lon = int(candidate.longitude * 1000)
        cand_norm = normalize_poi_name(candidate.name)

        matched_idx: int | None = None
        for d_lat in (-1, 0, 1):
            for d_lon in (-1, 0, 1):
                for idx in grid[(cell_lat + d_lat, cell_lon + d_lon)]:
                    existing = merged[idx]
                    dist = haversine_meters(
                        candidate.latitude,
                        candidate.longitude,
                        existing.latitude,
                        existing.longitude,
                    )
                    if dist > distance_threshold_m:
                        continue
                    sim = SequenceMatcher(None, cand_norm, norm_names[idx]).ratio()
                    if sim >= name_similarity_threshold or cand_norm == norm_names[idx]:
                        matched_idx = idx
                        break
                if matched_idx is not None:
                    break
            if matched_idx is not None:
                break

        if matched_idx is not None:
            merged[matched_idx] = _merge_pair(merged[matched_idx], candidate)
            norm_names[matched_idx] = normalize_poi_name(merged[matched_idx].name)
        else:
            new_idx = len(merged)
            merged.append(candidate)
            norm_names.append(cand_norm)
            grid[(cell_lat, cell_lon)].append(new_idx)

    return merged
