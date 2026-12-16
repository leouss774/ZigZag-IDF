"""Agent de narration du résultat (récit multilingue ancré sur les faits validés)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from agents.llm.client import LLMClient
from backend.app.core.cache import get_cache

PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "narrator.md"


def _load_narrator_prompt() -> str:
    if PROMPT_PATH.exists():
        return PROMPT_PATH.read_text(encoding="utf-8")
    return "Rédige un récit de journée concis à partir des étapes fournies sans inventer de faits."


def _deterministic_fallback_narrative(
    steps: list[dict[str, Any]],
    weather: dict[str, Any],
) -> str:
    if not steps:
        return "Aucune étape n'a pu être planifiée pour cette journée."

    lines: list[str] = []
    if weather.get("summary"):
        lines.append(f"Météo prévue : {weather['summary']}.")
    for step in steps:
        start = step.get("start_time", "?")
        end = step.get("end_time", "?")
        name = step.get("name") or step.get("poi_id")
        travel = step.get("travel_minutes", 0)
        lines.append(f"- {start}–{end} : {name} (trajet {travel} min)")
    return "\n".join(lines)


async def run_narrator(
    state: dict[str, Any],
    *,
    llm_client: LLMClient | None = None,
) -> dict[str, Any]:
    """Generate a natural-language day narrative grounded in validated `plan_steps`."""
    steps = list(state.get("plan_steps") or [])
    context = state.get("context") or {}
    weather = context.get("weather") or {}
    trip = state.get("trip_config") or {}
    language = str(trip.get("language") or "fr")

    if not steps:
        return {"narrative": _deterministic_fallback_narrative(steps, weather)}

    client = llm_client or LLMClient(cache=get_cache())
    facts_payload = {
        "language": language,
        "date": trip.get("date"),
        "weather": {
            "summary": weather.get("summary"),
            "is_rainy": weather.get("is_rainy"),
            "temp_min_c": weather.get("temp_min_c"),
            "temp_max_c": weather.get("temp_max_c"),
        },
        "steps": [
            {
                "start_time": s.get("start_time"),
                "end_time": s.get("end_time"),
                "name": s.get("name"),
                "category": s.get("category"),
                "travel_minutes": s.get("travel_minutes"),
                "locked": s.get("locked"),
            }
            for s in steps
        ],
    }

    resp = await client.complete(
        system_prompt=_load_narrator_prompt(),
        user_prompt=f"Langue cible: {language}\nDonnées validées:\n"
        + json.dumps(facts_payload, ensure_ascii=False),
    )
    if resp.is_fallback or not resp.content:
        return {"narrative": _deterministic_fallback_narrative(steps, weather)}
    return {"narrative": resp.content}
