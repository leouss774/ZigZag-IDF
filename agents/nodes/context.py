"""Agent de collecte du contexte (météo Open-Meteo et perturbations PRIM)."""

from __future__ import annotations

from datetime import date
from typing import Any

from agents.tools.prim_client import PrimClient
from agents.tools.weather_client import WeatherClient
from backend.app.core.cache import get_cache
from backend.app.db.session import SessionLocal


async def run_context(
    state: dict[str, Any],
    *,
    weather_client: WeatherClient | None = None,
    prim_client: PrimClient | None = None,
) -> dict[str, Any]:
    """Fetch daily weather forecast and IDFM transit disruptions."""
    trip = state.get("trip_config") or {}
    lat = float(trip.get("start_latitude", 48.8566))
    lon = float(trip.get("start_longitude", 2.3522))
    raw_date = trip.get("date")
    target_date = date.fromisoformat(raw_date) if isinstance(raw_date, str) else None

    cache = get_cache()
    w_client = weather_client or WeatherClient(cache=cache)
    p_client = prim_client or PrimClient(cache=cache, session_factory=SessionLocal)

    weather = await w_client.get_daily_forecast(
        latitude=lat, longitude=lon, target_date=target_date
    )
    disruptions = await p_client.get_line_disruptions()

    errors = list(state.get("errors") or [])
    if weather.uncertainty_reason:
        errors.append(weather.uncertainty_reason)
    if disruptions.get("uncertainty_reason"):
        errors.append(str(disruptions["uncertainty_reason"]))

    return {
        "context": {
            "weather": weather.model_dump(mode="json"),
            "is_rainy": weather.is_rainy,
            "disruptions": disruptions.get("disruptions", []),
        },
        "errors": errors,
    }
