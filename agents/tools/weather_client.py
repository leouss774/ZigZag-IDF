"""Client de données météorologiques (Open-Meteo) avec cache Redis et fallback."""

from __future__ import annotations

import logging
from datetime import UTC, date, datetime
from typing import Any

import httpx
from pydantic import BaseModel, Field

from backend.app.core.cache import RedisCache, build_cache_key

logger = logging.getLogger(__name__)

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

_RAINY_WMO_CODES = {
    51,
    53,
    55,
    56,
    57,
    61,
    63,
    65,
    66,
    67,
    80,
    81,
    82,
    95,
    96,
    99,
}

_WMO_LABELS_FR: dict[int, str] = {
    0: "Ciel dégagé",
    1: "Principalement dégagé",
    2: "Partiellement nuageux",
    3: "Couvert",
    45: "Brouillard",
    48: "Brouillard givrant",
    51: "Bruine légère",
    53: "Bruine modérée",
    55: "Bruine dense",
    61: "Pluie faible",
    63: "Pluie modérée",
    65: "Pluie forte",
    71: "Neige faible",
    80: "Averses faibles",
    81: "Averses modérées",
    82: "Averses violentes",
    95: "Orage",
}


class WeatherSnapshot(BaseModel):
    """Daily weather forecast snapshot for Île-de-France context & Plan B checks."""

    forecast_date: str
    latitude: float
    longitude: float
    weather_code: int | None = None
    summary: str = "Météo inconnue"
    temp_min_c: float | None = None
    temp_max_c: float | None = None
    precipitation_mm: float = 0.0
    precipitation_probability: int | None = None
    is_rainy: bool = False
    source: str = "open-meteo"
    is_fallback: bool = False
    is_stale: bool = False
    uncertainty_reason: str | None = None
    last_verified: datetime = Field(default_factory=lambda: datetime.now(UTC))


def _parse_open_meteo_daily(
    payload: dict[str, Any],
    *,
    target_date: str,
    latitude: float,
    longitude: float,
) -> WeatherSnapshot | None:
    daily = payload.get("daily")
    if not isinstance(daily, dict):
        return None
    times = daily.get("time") or []
    if target_date not in times:
        return None
    idx = times.index(target_date)

    def _pick(key: str) -> Any:
        values = daily.get(key)
        if isinstance(values, list) and idx < len(values):
            return values[idx]
        return None

    code_raw = _pick("weather_code")
    code = int(code_raw) if code_raw is not None else None
    precip_raw = _pick("precipitation_sum")
    precip_mm = float(precip_raw) if precip_raw is not None else 0.0
    prob_raw = _pick("precipitation_probability_max")
    precip_prob = int(prob_raw) if prob_raw is not None else None
    tmin_raw = _pick("temperature_2m_min")
    tmax_raw = _pick("temperature_2m_max")

    is_rainy = (
        (code in _RAINY_WMO_CODES)
        or (precip_mm >= 1.0)
        or (precip_prob is not None and precip_prob >= 55)
    )
    summary = _WMO_LABELS_FR.get(code, "Conditions variables") if code is not None else "Prévision"

    return WeatherSnapshot(
        forecast_date=target_date,
        latitude=latitude,
        longitude=longitude,
        weather_code=code,
        summary=summary,
        temp_min_c=float(tmin_raw) if tmin_raw is not None else None,
        temp_max_c=float(tmax_raw) if tmax_raw is not None else None,
        precipitation_mm=round(precip_mm, 1),
        precipitation_probability=precip_prob,
        is_rainy=is_rainy,
        source="open-meteo",
        is_fallback=False,
        is_stale=False,
    )


class WeatherClient:
    """Async Open-Meteo weather client with Redis caching and stale fallback."""

    def __init__(
        self,
        base_url: str = OPEN_METEO_URL,
        cache: RedisCache | None = None,
        ttl_seconds: int = 1800,
        timeout_seconds: float = 8.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = base_url
        self.cache = cache
        self.ttl_seconds = ttl_seconds
        self.timeout_seconds = timeout_seconds
        self._transport = transport

    async def get_daily_forecast(
        self,
        *,
        latitude: float = 48.8566,
        longitude: float = 2.3522,
        target_date: date | None = None,
    ) -> WeatherSnapshot:
        """Fetch daily forecast for an IDF location, falling back gracefully on error."""
        day = target_date or datetime.now(UTC).date()
        day_str = day.isoformat()
        cache_key = build_cache_key(
            "weather",
            "idf",
            f"{round(latitude, 2)}_{round(longitude, 2)}_{day_str}",
        )

        if self.cache is not None:
            cached = self.cache.get_with_stale(cache_key)
            if cached is not None and not cached.is_stale:
                return WeatherSnapshot.model_validate(cached.value)

        params = {
            "latitude": round(latitude, 4),
            "longitude": round(longitude, 4),
            "daily": (
                "weather_code,temperature_2m_max,temperature_2m_min,"
                "precipitation_sum,precipitation_probability_max"
            ),
            "timezone": "Europe/Paris",
            "start_date": day_str,
            "end_date": day_str,
        }
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds, transport=self._transport
            ) as client:
                response = await client.get(self.base_url, params=params)
                response.raise_for_status()
                parsed = _parse_open_meteo_daily(
                    response.json(),
                    target_date=day_str,
                    latitude=latitude,
                    longitude=longitude,
                )
                if parsed is not None:
                    if self.cache is not None:
                        self.cache.set_with_stale(
                            cache_key,
                            parsed.model_dump(mode="json"),
                            ttl_seconds=self.ttl_seconds,
                        )
                    return parsed
                reason = f"Open-Meteo returned no daily data for {day_str}"
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Open-Meteo lookup failed: %s", exc)
            reason = f"Open-Meteo error ({type(exc).__name__}); fallback used"

        if self.cache is not None:
            stale = self.cache.get_with_stale(cache_key)
            if stale is not None:
                snap = WeatherSnapshot.model_validate(stale.value)
                return snap.model_copy(
                    update={
                        "is_stale": True,
                        "is_fallback": True,
                        "uncertainty_reason": f"{reason} (stale cached forecast)",
                    }
                )

        return WeatherSnapshot(
            forecast_date=day_str,
            latitude=latitude,
            longitude=longitude,
            summary="Prévision indisponible",
            is_rainy=False,
            source="fallback",
            is_fallback=True,
            is_stale=False,
            uncertainty_reason=reason,
        )
