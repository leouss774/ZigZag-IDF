"""Agent de replanification en temps réel (pluie, fermeture, retard, perturbation)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from agents.llm.client import LLMClient
from agents.nodes.optimizer import run_optimizer
from backend.app.core.cache import get_cache
from shared.messaging import (
    REPLANNER,
    TRAVELLER,
    VALIDATOR,
    Performative,
    inbox,
    message,
    posted,
)

# A leg this short is walked (see the transport matrix).
MAX_WALK_LEG_MIN = 15

REPLANNER_PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "replanner.md"


def run_replanner(state: dict[str, Any]) -> dict[str, Any]:
    """Answer a repair request from the Validator, or an event from the traveller.

    The Replanner is free to refuse: it says why and leaves the plan as it is.
    """
    requests = inbox(state, REPLANNER, Performative.REQUEST)
    request = requests[-1] if requests else None
    repair = request is not None and request["sender"] == VALIDATOR
    if repair:
        return _repair(state, request)
    return _adapt(state, request)


def _answer(
    state: dict[str, Any],
    request: dict[str, Any] | None,
    performative: Performative,
    content: dict[str, Any],
) -> dict[str, Any]:
    receiver = request["sender"] if request else TRAVELLER
    return message(state, performative, REPLANNER, receiver, content, reply_to=request)


def _repair(state: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    locked = {str(x) for x in (state.get("locked_ids") or [])}
    excluded = {str(x) for x in (state.get("excluded_poi_ids") or [])}
    asked = {str(x) for x in request["content"].get("rejected_poi_ids") or []}
    droppable = asked - locked - excluded
    if not droppable:
        why = "no place can be dropped without breaking a lock"
        return {
            "messages": posted(
                state, _answer(state, request, Performative.REFUSE, {"reason": why})
            ),
            "replan_reason": f"Réparation refusée : {why}",
        }
    agree = _answer(state, request, Performative.AGREE, {"drop": sorted(droppable)})
    return _rebuild(
        state,
        excluded | droppable,
        dict(state.get("context") or {}),
        "Replan triggered by validation_retry",
        agree,
    )


def _adapt(state: dict[str, Any], request: dict[str, Any] | None) -> dict[str, Any]:
    # The request carries the event; direct callers may only set ``live_event``.
    event = (request["content"] if request else state.get("live_event")) or {}
    trigger = str(event.get("type") or "").lower()
    context = dict(state.get("context") or {})
    excluded = {str(x) for x in (state.get("excluded_poi_ids") or [])}
    known = {str(p.get("id")) for p in state.get("pois") or []}

    if trigger == "rain":
        context["is_rainy"] = True
        context["forced_rain"] = True
        reason = "Pluie détectée : bascule vers des activités intérieures (Plan B)"
    elif trigger == "closure":
        if str(event.get("poi_id")) not in known:
            return _decline(state, request, Performative.REFUSE, "this place is not in the plan")
        excluded.add(str(event["poi_id"]))
        reason = f"Fermeture imprévue de {event['poi_id']} : remplacement"
    elif trigger == "delay":
        delay_min = int(event.get("delay_minutes", 30))
        trip = dict(state.get("trip_config") or {})
        trip["day_start_min"] = int(trip.get("day_start_min", 9 * 60)) + delay_min
        state = {**state, "trip_config": trip}
        reason = f"Retard de {delay_min} min : réajustement de l'itinéraire"
    elif trigger == "disruption":
        if not state.get("travel_matrix_min"):
            return _decline(state, request, Performative.REFUSE, "no travel times to adjust")
        factor = float(event.get("slowdown", 1.5))
        # Walking legs do not depend on the network.
        matrix = [
            [round(leg * factor) if leg > MAX_WALK_LEG_MIN else leg for leg in row]
            for row in state["travel_matrix_min"]
        ]
        state = {**state, "travel_matrix_min": matrix}
        reason = f"Perturbation des transports : trajets x{factor:g}"
    elif trigger == "edit":
        reason = "Modification demandée par le voyageur"
    else:
        return _decline(state, request, Performative.NOT_UNDERSTOOD, f"unknown event {trigger!r}")

    agree = _answer(state, request, Performative.AGREE, {"event": trigger})
    return _rebuild(state, excluded, context, reason, agree)


def _decline(
    state: dict[str, Any],
    request: dict[str, Any] | None,
    performative: Performative,
    why: str,
) -> dict[str, Any]:
    return {
        "messages": posted(state, _answer(state, request, performative, {"reason": why})),
        "replan_reason": f"Demande refusée : {why}",
    }


def _rebuild(
    state: dict[str, Any],
    excluded: set[str],
    context: dict[str, Any],
    reason: str,
    agree: dict[str, Any],
) -> dict[str, Any]:
    opt_result = run_optimizer(
        {**state, "context": context, "excluded_poi_ids": sorted(excluded)}
    )
    proposal = message(
        state,
        Performative.PROPOSE,
        REPLANNER,
        VALIDATOR,
        {"steps": [s["poi_id"] for s in opt_result["plan_steps"]]},
    )
    return {
        "trip_config": state.get("trip_config") or {},
        "travel_matrix_min": state.get("travel_matrix_min") or [],
        "plan_steps": opt_result["plan_steps"],
        "context": context,
        "excluded_poi_ids": sorted(excluded),
        "replan_reason": reason,
        "messages": posted(state, agree, proposal),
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
