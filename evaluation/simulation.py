"""Simulation: synthetic travellers, changeable inputs, tracked metrics.

A run compares two days for the same traveller: "before" (the traveller's own settings)
and "after" (changed inputs, then an optional live event). Both go through the real main
graph. Only the sensors are scripted: a fixed date and a dry forecast, so that two runs
with the same inputs can be compared.

Run ``python -m evaluation.simulation`` for every scenario and every traveller.
"""

import asyncio
import math
import time
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field

from agents.graph.main_graph import build_main_graph
from agents.graph.supervisor import Intent
from agents.llm.client import LLMClient
from agents.tools.mcp_client import make_places_client, make_prim_client
from agents.tools.weather_client import WeatherClient, WeatherSnapshot
from evaluation.personas.catalog import MAIN_PERSONAS
from optimization.constraints import check_dietary_and_pmr, validate_itinerary_steps
from personalization.profiling import build_questionnaire_profile
from shared.messaging import REPLANNER, TRAVELLER, Performative, message

# A Saturday: most places are open, and the same day is used for every run.
SIMULATION_DATE = "2027-01-09"
LATENCY_TARGET_S = 15.0

START_POINTS: dict[str, tuple[float, float]] = {
    "central_paris": (48.8566, 2.3522),
    "montmartre": (48.8867, 2.3431),
    "la_defense": (48.8918, 2.2362),
}

TravellerId = Literal["sofia", "hiroshi_aiko", "famille_martin", "karim"]
StartId = Literal["central_paris", "montmartre", "la_defense"]
Event = Literal["none", "rain", "closure", "disruption", "delay"]


class SimulationInput(BaseModel):
    """What the person running the simulation can change."""

    traveller: TravellerId = "sofia"
    start: StartId = "central_paris"
    # ``None`` keeps the traveller's own setting.
    budget_eur: float | None = Field(None, ge=0, le=1000)
    reduced_mobility: bool | None = None
    vegetarian: bool = False
    # Ask to keep a place of the first day, preferably one the new rules forbid.
    insist: bool = False
    event: Event = "none"


# The scenarios of the report and of the screen.
SCENARIOS: dict[str, dict[str, Any]] = {
    "rain": {"event": "rain"},
    "tight_budget": {"budget_eur": 5},
    "reduced_mobility": {"reduced_mobility": True},
    "insist": {"reduced_mobility": True, "insist": True},
    "disruption": {"event": "disruption", "start": "la_defense"},
    "closure": {"event": "closure"},
    "delay": {"event": "delay"},
}

_EVENT_CONTENT: dict[str, dict[str, Any]] = {
    "rain": {"type": "rain"},
    "closure": {"type": "closure"},
    "disruption": {"type": "disruption", "slowdown": 2.0},
    "delay": {"type": "delay", "delay_minutes": 90},
}


class SimulatedStep(BaseModel):
    poi_id: str
    name: str
    category: str
    start_time: str
    end_time: str
    travel_minutes: int
    price_eur: float | None = None
    outdoor: bool = False


class Metrics(BaseModel):
    """The KPIs of one day. ``None`` means there was nothing to measure."""

    feasible: bool
    violations: int
    places: int
    mean_affinity: float | None
    travel_minutes: int
    cost_eur: float
    outdoor_visits: int
    vetoed: int
    messages: int
    latency_s: float


class Day(BaseModel):
    steps: list[SimulatedStep]
    metrics: Metrics


class AgentExchange(BaseModel):
    sender: str
    receiver: str
    performative: str
    summary: str


class SimulationResult(BaseModel):
    before: Day
    after: Day
    # Why the Replanner declined the event, if it did.
    refusal: str | None = None
    added: list[str]
    removed: list[str]
    conversation: list[AgentExchange]


class _ForecastDry(WeatherClient):
    """The simulated sky: always dry, so that rain only comes from the rain event."""

    async def get_daily_forecast(self, *, latitude=48.8566, longitude=2.3522, target_date=None):
        day = (target_date or date.fromisoformat(SIMULATION_DATE)).isoformat()
        return WeatherSnapshot(
            forecast_date=day,
            latitude=latitude,
            longitude=longitude,
            summary="Simulated dry day",
            source="simulation",
        )


@dataclass
class Clients:
    places: Any
    prim: Any
    weather: Any
    llm: Any


def default_clients() -> Clients:
    # No LLM key: the narrative stays deterministic and nothing leaves the machine.
    return Clients(make_places_client(), make_prim_client(), _ForecastDry(), LLMClient(api_key=""))


def _graph(clients: Clients) -> Any:
    return build_main_graph(
        places_client=clients.places,
        prim_client=clients.prim,
        weather_client=clients.weather,
        llm_client=clients.llm,
    )


def _trip(traveller: str, start: str, overrides: Mapping[str, Any]) -> dict[str, Any]:
    persona = next(p for p in MAIN_PERSONAS if p.persona_id == traveller)
    latitude, longitude = START_POINTS[start]
    pmr = overrides.get("reduced_mobility")
    hard = {
        "pmr": bool(persona.hard_constraints.get("pmr")) if pmr is None else pmr,
        "dietary": ["vegetarian"] if overrides.get("vegetarian") else [],
    }
    trip: dict[str, Any] = {
        "date": SIMULATION_DATE,
        "start_latitude": latitude,
        "start_longitude": longitude,
        "search_radius_m": 4000,
        "hard_constraints": hard,
    }
    if overrides.get("budget_eur") is not None:
        trip["budget_eur"] = overrides["budget_eur"]
    return trip


def _profile(traveller: str) -> dict[str, Any]:
    persona = next(p for p in MAIN_PERSONAS if p.persona_id == traveller)
    return build_questionnaire_profile(persona.answers)[0].model_dump(mode="json")


async def _plan(
    clients: Clients,
    profile: dict[str, Any],
    trip: dict[str, Any],
    locked: Sequence[str] = (),
    pois: Sequence[dict[str, Any]] = (),
) -> tuple[dict[str, Any], float]:
    conversation = {"conversation_id": uuid.uuid4().hex}
    state = {
        "intent": Intent.PLAN.value,
        "trip_config": trip,
        "profile": profile,
        "locked_ids": list(locked),
        "pois": list(pois),
        **conversation,
        "messages": [
            message(
                conversation,
                Performative.REQUEST,
                TRAVELLER,
                "guardian",
                {"action": "lock", "poi_id": poi_id},
            )
            for poi_id in locked
        ],
    }
    started = time.perf_counter()
    out = await _graph(clients).ainvoke(state)
    return out, time.perf_counter() - started


async def _live(
    clients: Clients, planned: dict[str, Any], event: str
) -> tuple[dict[str, Any], float, str | None]:
    content = dict(_EVENT_CONTENT[event])
    steps = planned.get("plan_steps") or []
    if event == "closure" and steps:
        content["poi_id"] = steps[0]["poi_id"]
    conversation = {"conversation_id": uuid.uuid4().hex}
    request = message(conversation, Performative.REQUEST, TRAVELLER, REPLANNER, content)
    carried = (
        "trip_config",
        "pois",
        "context",
        "plan_steps",
        "scores_by_id",
        "travel_matrix_min",
        "locked_ids",
        "excluded_poi_ids",
    )
    state = {key: planned[key] for key in carried if key in planned}
    state |= {
        "intent": Intent.LIVE.value,
        "live_event": content,
        **conversation,
        "messages": [request],
    }
    started = time.perf_counter()
    out = await _graph(clients).ainvoke(state)
    elapsed = time.perf_counter() - started
    refusal = next(
        (
            m["content"].get("reason")
            for m in out.get("messages", [])
            if m["sender"] == REPLANNER
            and m["performative"] in (Performative.REFUSE, Performative.NOT_UNDERSTOOD)
        ),
        None,
    )
    merged = {**planned, **{key: out[key] for key in carried if key in out}}
    merged["is_valid"] = out.get("is_valid", planned.get("is_valid"))
    # A refusal leaves the day as it was.
    if refusal:
        merged["plan_steps"] = steps
    merged["messages"] = [*planned.get("messages", []), *out.get("messages", [])]
    return merged, elapsed, refusal


def _day(out: Mapping[str, Any], latency_s: float) -> Day:
    pois = {str(p["id"]): p for p in out.get("pois") or []}
    trip = out.get("trip_config") or {}
    hard = trip.get("hard_constraints") or {}
    raw = list(out.get("plan_steps") or [])
    scores = out.get("scores_by_id") or {}
    steps = []
    for step in raw:
        poi = pois.get(str(step["poi_id"]), {})
        steps.append(
            SimulatedStep(
                poi_id=str(step["poi_id"]),
                name=str(step.get("name") or step["poi_id"]),
                category=str(step.get("category") or "activity"),
                start_time=step["start_time"],
                end_time=step["end_time"],
                travel_minutes=int(step.get("travel_minutes", 0)),
                price_eur=poi.get("price_eur"),
                outdoor=poi.get("indoor") is False,
            )
        )
    # Checked here again, independently of what the agents concluded.
    violations = validate_itinerary_steps(
        raw,
        pois_by_id=pois,
        dietary_constraints=hard.get("dietary") or [],
        require_pmr=bool(hard.get("pmr")),
        budget_eur=trip.get("budget_eur"),
        weekday_idx=date.fromisoformat(SIMULATION_DATE).weekday(),
    )
    ranked = [scores[s.poi_id] for s in steps if s.poi_id in scores]
    return Day(
        steps=steps,
        metrics=Metrics(
            feasible=bool(steps) and not violations,
            violations=len(violations),
            places=len(steps),
            mean_affinity=round(sum(ranked) / len(ranked), 3) if ranked else None,
            travel_minutes=sum(s.travel_minutes for s in steps),
            cost_eur=round(sum(s.price_eur or 0 for s in steps), 2),
            outdoor_visits=sum(s.outdoor for s in steps),
            vetoed=len(out.get("vetoed") or []),
            messages=len(out.get("messages") or []),
            latency_s=round(latency_s, 2),
        ),
    )


def _summary(content: Mapping[str, Any], names: Mapping[str, str]) -> str:
    def name(poi_id: Any) -> str:
        return names.get(str(poi_id), str(poi_id))

    parts = []
    for key, value in content.items():
        if key == "priorities":
            parts.append(f"priorities for {len(value)} places")
        elif key == "poi_id":
            parts.append(f"place: {name(value)}")
        elif key in ("vetoed", "drop", "rejected_poi_ids", "steps"):
            shown = ", ".join(name(v) for v in value[:3])
            more = f" +{len(value) - 3}" if len(value) > 3 else ""
            label = {"rejected_poi_ids": "rejected", "steps": "day"}.get(key, key)
            parts.append(f"{label}: {shown}{more}" if value else f"{label}: none")
        elif isinstance(value, list):
            parts.append(f"{key}: {'; '.join(str(v) for v in value[:2])}")
        else:
            parts.append(f"{key}: {value}")
    return " · ".join(parts)


def _compare(
    before: Mapping[str, Any],
    before_s: float,
    after: Mapping[str, Any],
    after_s: float,
    refusal: str | None,
) -> SimulationResult:
    first, second = _day(before, before_s), _day(after, after_s)
    names = {
        str(p["id"]): str(p.get("name") or p["id"])
        for p in [*(before.get("pois") or []), *(after.get("pois") or [])]
    }
    # Vetoed places are no longer in ``pois``.
    names |= {v["poi_id"]: str(v.get("name") or v["poi_id"]) for v in after.get("vetoed") or []}
    names |= {str(p["id"]): str(p.get("name") or p["id"]) for p in before.get("pois") or []}
    old = {s.poi_id for s in first.steps}
    new = {s.poi_id for s in second.steps}
    return SimulationResult(
        before=first,
        after=second,
        refusal=refusal,
        added=sorted(new - old),
        removed=sorted(old - new),
        conversation=[
            AgentExchange(
                sender=m["sender"],
                receiver=m["receiver"],
                performative=m["performative"],
                summary=_summary(m["content"], names),
            )
            for m in after.get("messages") or []
        ],
    )


async def simulate(
    inputs: SimulationInput,
    clients: Clients | None = None,
    baseline: tuple[dict[str, Any], float] | None = None,
) -> SimulationResult:
    """Plan the traveller's own day, then the changed one, and measure both."""
    clients = clients or default_clients()
    profile = _profile(inputs.traveller)
    before, before_s = baseline or await _plan(
        clients, profile, _trip(inputs.traveller, inputs.start, {})
    )

    overrides = inputs.model_dump()
    trip = _trip(inputs.traveller, inputs.start, overrides)
    locked: list[str] = []
    if inputs.insist and before.get("plan_steps"):
        pois = {str(p["id"]): p for p in before["pois"]}
        chosen = [str(s["poi_id"]) for s in before["plan_steps"]]
        forbidden = [
            i
            for i in chosen
            if check_dietary_and_pmr(pois[i], require_pmr=trip["hard_constraints"]["pmr"])
        ]
        locked = [(forbidden or chosen)[0]]

    # Same request as the baseline: reuse it rather than plan the same day twice.
    if trip == _trip(inputs.traveller, inputs.start, {}) and not locked:
        after, after_s = before, before_s
    else:
        # To insist is to ask about a known place: the Guardian then judges the same
        # candidates as before, and says why it refuses, instead of searching again.
        candidates = before["pois"] if locked else ()
        after, after_s = await _plan(clients, profile, trip, locked, candidates)

    refusal = None
    if inputs.event != "none":
        after, after_s, refusal = await _live(clients, after, inputs.event)
    return _compare(before, before_s, after, after_s, refusal)


# --- Report ---------------------------------------------------------------------------


def p95(values: Sequence[float]) -> float:
    ordered = sorted(values)
    return ordered[math.ceil(0.95 * len(ordered)) - 1]


async def run_report(clients: Clients | None = None) -> list[tuple[str, str, SimulationResult]]:
    """Every scenario for every traveller, as (scenario, traveller, result)."""
    clients = clients or default_clients()
    baselines: dict[tuple[str, str], tuple[dict[str, Any], float]] = {}
    rows = []
    for persona in MAIN_PERSONAS:
        traveller = persona.persona_id
        for scenario, changes in SCENARIOS.items():
            inputs = SimulationInput(traveller=traveller, **changes)
            key = (traveller, inputs.start)
            if key not in baselines:
                baselines[key] = await _plan(
                    clients, _profile(traveller), _trip(traveller, inputs.start, {})
                )
            rows.append(
                (scenario, traveller, await simulate(inputs, clients, baseline=baselines[key]))
            )
    return rows


def format_report(rows: Sequence[tuple[str, str, SimulationResult]]) -> str:
    """Markdown: one line per run (before -> after), then the totals."""
    lines = [
        (
            "| Scenario | Traveller | Places | Affinity | Travel min | Cost EUR | Outdoor "
            "| Violations | Vetoed | Latency s |"
        ),
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for scenario, traveller, result in rows:
        a, b = result.before.metrics, result.after.metrics
        note = " (refused)" if result.refusal else ""
        lines.append(
            f"| {scenario}{note} | {traveller} | {a.places} -> {b.places} "
            f"| {a.mean_affinity} -> {b.mean_affinity} "
            f"| {a.travel_minutes} -> {b.travel_minutes} | {a.cost_eur:g} -> {b.cost_eur:g} "
            f"| {a.outdoor_visits} -> {b.outdoor_visits} | {b.violations} | {b.vetoed} "
            f"| {b.latency_s} |"
        )
    afters = [result.after.metrics for _, _, result in rows]
    latency = p95([m.latency_s for m in afters])
    lines += [
        "",
        f"- Runs: {len(afters)}",
        f"- Feasible days: {sum(m.feasible for m in afters) / len(afters):.0%}",
        f"- Hard constraint violations: {sum(m.violations for m in afters)} (target 0)",
        f"- p95 latency: {latency:.1f} s (target < {LATENCY_TARGET_S:g} s)",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    print(format_report(asyncio.run(run_report())))
