"""Place photos from Wikimedia Commons (freely licensed, credited in the UI)."""

from __future__ import annotations

import logging
import time
from collections.abc import Sequence
from typing import Any
from urllib.parse import quote

import httpx

from data.models import NormalizedPOI

logger = logging.getLogger(__name__)

WIKIDATA_API_URL = "https://www.wikidata.org/w/api.php"
COMMONS_FILE_URL = "https://commons.wikimedia.org/wiki/Special:FilePath/"
IMAGE_WIDTH = 960
_BATCH_SIZE = 50
# Wikidata rejects rapid bursts of anonymous requests (HTTP 429).
_PAUSE_SECONDS = 1.0
_MAX_ATTEMPTS = 4


def commons_image_url(filename: str) -> str:
    """Resized image URL of a Commons file name, with or without the ``File:`` prefix."""
    name = filename.removeprefix("File:").strip().replace(" ", "_")
    return f"{COMMONS_FILE_URL}{quote(name)}?width={IMAGE_WIDTH}"


def _first_image(entity: dict[str, Any]) -> str | None:
    for claim in entity.get("claims", {}).get("P18", []):
        value = claim.get("mainsnak", {}).get("datavalue", {}).get("value")
        if isinstance(value, str):
            return value
    return None


def _fetch_entities(client: httpx.Client, params: dict[str, str]) -> dict[str, Any]:
    for attempt in range(1, _MAX_ATTEMPTS + 1):
        response = client.get(WIKIDATA_API_URL, params=params)
        if response.status_code != 429 or attempt == _MAX_ATTEMPTS:
            break
        retry_after = response.headers.get("retry-after", "")
        time.sleep(float(retry_after) if retry_after.isdigit() else 5.0 * attempt)
    response.raise_for_status()
    return response.json().get("entities", {})


def add_images(
    pois: Sequence[NormalizedPOI], transport: httpx.BaseTransport | None = None
) -> list[NormalizedPOI]:
    """Fill ``image_url`` from the OSM ``wikimedia_commons`` or ``wikidata`` tags.

    A failed Wikidata batch is logged and leaves its places without a photo.
    """
    results = list(pois)
    pending: dict[str, list[int]] = {}
    for i, poi in enumerate(results):
        if poi.image_url:
            continue
        commons = str(poi.raw_tags.get("wikimedia_commons") or "")
        qid = str(poi.raw_tags.get("wikidata") or "")
        if commons.startswith("File:"):
            results[i] = poi.model_copy(update={"image_url": commons_image_url(commons)})
        elif qid.startswith("Q") and qid[1:].isdigit():
            pending.setdefault(qid, []).append(i)

    ids = list(pending)
    headers = {"User-Agent": "ZigZag-IDF/0.1 (Ile-de-France tourism assistant)"}
    with httpx.Client(timeout=30.0, headers=headers, transport=transport) as client:
        for start in range(0, len(ids), _BATCH_SIZE):
            params = {
                "action": "wbgetentities",
                "ids": "|".join(ids[start : start + _BATCH_SIZE]),
                "props": "claims",
                "format": "json",
            }
            if start:
                time.sleep(_PAUSE_SECONDS)
            try:
                entities = _fetch_entities(client, params)
            except (httpx.HTTPError, ValueError) as exc:
                logger.warning("Wikidata image lookup failed: %s", exc)
                continue
            for qid, entity in entities.items():
                filename = _first_image(entity)
                if filename is None:
                    continue
                for i in pending.get(qid, []):
                    results[i] = results[i].model_copy(
                        update={"image_url": commons_image_url(filename)}
                    )
    return results
