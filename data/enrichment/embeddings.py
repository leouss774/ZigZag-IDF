"""Deterministic 384-dimensional feature-hashing embeddings for pgvector search."""

from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from data.models import EnrichedPOI

EMBEDDING_DIM = 384


def _tokenize(text: str) -> list[str]:
    decomposed = unicodedata.normalize("NFKD", text)
    ascii_text = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    words = re.findall(r"[a-z0-9]{2,}", ascii_text.lower())
    bigrams = [f"{words[i]}_{words[i + 1]}" for i in range(len(words) - 1)]
    return words + bigrams


def compute_text_embedding(text: str, dim: int = EMBEDDING_DIM) -> list[float]:
    """Compute an L2-normalized deterministic hashed embedding vector of length `dim`."""
    vec = [0.0] * dim
    tokens = _tokenize(text)
    if not tokens:
        return vec

    for token in tokens:
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        bucket = int.from_bytes(digest[:4], "little") % dim
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[bucket] += sign

    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0.0:
        return vec
    return [round(v / norm, 6) for v in vec]


def compute_poi_embedding(poi: EnrichedPOI) -> list[float]:
    """Build a 384-d semantic representation for a POI from its enriched metadata."""
    parts = [
        poi.name,
        poi.category,
        poi.subcategory or "",
        poi.city or "",
        " ".join(poi.tags),
        poi.description or "",
    ]
    return compute_text_embedding(" ".join(p for p in parts if p))

