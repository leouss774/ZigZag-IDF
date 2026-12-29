"""Agent de replanification en temps réel (pluie, fermeture, retard, perturbation)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from agents.llm.client import LLMClient
from agents.nodes.optimizer import run_optimizer
from backend.app.core.cache import get_cache

# A leg this short is walked (see the transport matrix).
MAX_WALK_LEG_MIN = 15

REPLANNER_PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "replanner.md"


def run_replanner(state: dict[str, Any]) -> dict[str, Any]:
    """Adapt the itinerary when an unexpected event (rain, closure, delay) occurs."""
    live_event = state.get("live_event") or {}
    context = dict(state.get("context") or {})
    excluded = {str(x) for x in (state.get("excluded_poi_ids") or [])}

    trigger = str(live_event.get("type") or "").lower()
    # A retry answers the validator: the live event was already applied, and applying
    # a delay twice would shift the day again.
    if int(state.get("retry_count", 0)) > 0:
        excluded.update(str(x) for x in (state.get("rejected_poi_ids") or []))
        trigger = "validation_retry"
    reason = f"Replan triggered by {trigger or 'validation_retry'}"

    if trigger == "rain":
        context["is_rainy"] = True
        context["forced_rain"] = True
        reason = "Pluie détectée : bascule vers des activités intérieures (Plan B)"
    elif trigger == "disruption" and state.get("travel_matrix_min"):
        factor = float(live_event.get("slowdown", 1.5))
        # Walking legs do not depend on the network.
        matrix = [
            [round(leg * factor) if leg > MAX_WALK_LEG_MIN else leg for leg in row]
            for row in state["travel_matrix_min"]
        ]
        state = {**state, "travel_matrix_min": matrix}
        reason = f"Perturbation des transports : trajets x{factor:g}"
    elif trigger == "closure" and live_event.get("poi_id"):
        excluded.add(str(live_event["poi_id"]))
        reason = f"Fermeture imprévue de {live_event['poi_id']} : remplacement"
    elif trigger == "delay":
        delay_min = int(live_event.get("delay_minutes", 30))
        trip = dict(state.get("trip_config") or {})
        trip["day_start_min"] = int(trip.get("day_start_min", 9 * 60)) + delay_min
        state = {**state, "trip_config": trip}
        reason = f"Retard de {delay_min} min : réajustement de l'itinéraire"

    updated_state = {
        **state,
        "context": context,
        "excluded_poi_ids": sorted(excluded),
    }
    opt_result = run_optimizer(updated_state)
    return {
        "trip_config": state.get("trip_config") or {},
        "travel_matrix_min": state.get("travel_matrix_min") or [],
        "plan_steps": opt_result["plan_steps"],
        "context": context,
        "excluded_poi_ids": sorted(excluded),
        "replan_reason": reason,
    }


async def explain_replan(
    state: dict[str, Any],
    *,
    llm_client: LLMClient | None = None,
) -> str:
    """Generate a short grounded explanation for a replanned itinerary."""
    reason = str(state.get("replan_reason") or "Itinéraire adapté.")
    steps = list(state.get("plan_steps") or [])
    client = llm_client or LLMClient(cache=get_cache())

    system_prompt = (
        REPLANNER_PROMPT_PATH.read_text(encoding="utf-8")
        if REPLANNER_PROMPT_PATH.exists()
        else "Explique brièvement la replanification à partir des faits fournis."
    )
    user_payload = json.dumps(
        {
            "reason": reason,
            "new_steps": [
                {"start": s.get("start_time"), "end": s.get("end_time"), "name": s.get("name")}
                for s in steps
            ],
        },
        ensure_ascii=False,
    )
    resp = await client.complete(system_prompt=system_prompt, user_prompt=user_payload, max_tokens=200)
    return resp.content if (not resp.is_fallback and resp.content) else reason
