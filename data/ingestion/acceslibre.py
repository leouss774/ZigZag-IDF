"""Acceslibre (beta.gouv.fr) ERP accessibility client for Île-de-France."""

from __future__ import annotations

import logging
from typing import Any

import httpx
from pydantic import BaseModel

from backend.app.config import settings
from backend.app.core.cache import RedisCache, build_cache_key, hash_params

logger = logging.getLogger(__name__)


class AccessibilityRecord(BaseModel):
    """Structured accessibility details from Acceslibre."""

    name: str
    commune: str | None = None
    postal_code: str | None = None
    pmr: bool | None = None
    entrance_accessible: bool | None = None
    sanitaires_adaptes: bool | None = None
    source: str = "acceslibre"
    license: str = "Licence Ouverte / Open Licence 2.0 (Acceslibre)"


def _parse_acceslibre_erp(item: dict[str, Any]) -> AccessibilityRecord | None:
    name = str(item.get("nom") or item.get("name") or "").strip()
    if not name:
        return None
    acc = item.get("accessibilite") or {}
    if not isinstance(acc, dict):
        acc = {}

    entree = acc.get("entree") if isinstance(acc.get("entree"), dict) else {}
    cheminement = acc.get("cheminement_ext") if isinstance(acc.get("cheminement_ext"), dict) else {}
    sanitaires = acc.get("sanitaires") if isinstance(acc.get("sanitaires"), dict) else {}

    entree_ok = entree.get("entree_plain_pied")
    if entree_ok is None:
        entree_ok = entree.get("entree_aide_humaine")
    ext_ok = cheminement.get("cheminement_plain_pied")

    pmr: bool | None = None
    if entree_ok is True and (ext_ok is None or ext_ok is True):
        pmr = True
    elif entree_ok is False or ext_ok is False:
        pmr = False

    return AccessibilityRecord(
        name=name,
        commune=item.get("commune"),
        postal_code=item.get("code_postal"),
        pmr=pmr,
        entrance_accessible=entree_ok if isinstance(entree_ok, bool) else None,
        sanitaires_adaptes=(
            sanitaires.get("sanitaires_adaptes")
            if isinstance(sanitaires.get("sanitaires_adaptes"), bool)
            else None
        ),
    )


class AcceslibreClient:
    """Async client for Acceslibre ERPs with Redis caching and graceful no-key fallback."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        cache: RedisCache | None = None,
        timeout_seconds: float = 8.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.api_key = api_key if api_key is not None else settings.acceslibre_api_key
        self.base_url = (base_url or settings.acceslibre_base_url).rstrip("/")
        self.cache = cache
        self.timeout_seconds = timeout_seconds
        self._transport = transport

    async def search_erp(
        self,
        *,
        query: str,
        postal_code: str | None = None,
        limit: int = 5,
    ) -> dict[str, Any]:
        """Search Acceslibre for ERP accessibility metadata; returns empty fallback without key."""
        cache_key = build_cache_key(
            "acceslibre",
            "erp",
            hash_params({"q": query.strip().lower(), "cp": postal_code or "", "limit": limit}),
        )
        if self.cache is not None:
            cached = self.cache.get_with_stale(cache_key)
            if cached is not None and not cached.is_stale:
                return dict(cached.value)

        if not self.api_key:
            return {
                "results": [],
                "is_fallback": True,
                "is_stale": False,
                "uncertainty_reason": "ACCESLIBRE_API_KEY not configured",
            }

        params: dict[str, Any] = {"q": query, "page_size": limit}
        if postal_code:
            params["code_postal"] = postal_code

        headers = {
            "Authorization": f"Api-Key {self.api_key}",
            "Accept": "application/json",
        }
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds, transport=self._transport
            ) as client:
                response = await client.get(f"{self.base_url}/erps/", params=params, headers=headers)
                response.raise_for_status()
                payload = response.json()

            records = []
            for item in payload.get("results", []):
                parsed = _parse_acceslibre_erp(item)
                if parsed is not None:
                    records.append(parsed.model_dump(mode="json"))

            result = {
                "results": records,
                "is_fallback": False,
                "is_stale": False,
                "uncertainty_reason": None,
            }
            if self.cache is not None:
                self.cache.set_with_stale(cache_key, result, ttl_seconds=21600)
            return result
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Acceslibre lookup failed: %s", exc)
            if self.cache is not None:
                stale = self.cache.get_with_stale(cache_key)
                if stale is not None:
                    data = dict(stale.value)
                    data["is_stale"] = True
                    data["is_fallback"] = True
                    data["uncertainty_reason"] = "Acceslibre unavailable; served stale cache"
                    return data
            return {
                "results": [],
                "is_fallback": True,
                "is_stale": False,
                "uncertainty_reason": f"Acceslibre error ({type(exc).__name__})",
            }
