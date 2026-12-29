"""Routes de planification, replanification temps réel, mode Maintenant et export."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from agents.graph.main_graph import build_main_graph
from agents.graph.supervisor import Intent
from agents.llm.client import LLMClient
from agents.nodes.narrator import run_narrator
from agents.nodes.replanner import explain_replan
from agents.tools.mcp_client import make_places_client, make_weather_client
from agents.tools.places_client import PlacesClient
from agents.tools.prim_client import PrimClient
from agents.tools.weather_client import WeatherClient
from backend.app.api.profile import StoreDep, get_record_or_404
from backend.app.api.transport import get_prim_client
from backend.app.core.cache import get_cache
from backend.app.db.models.plan import PlanRecord
from backend.app.db.repositories.poi_repo import get_poi_by_id, search_pois
from backend.app.db.session import get_db
from shared.messaging import (
    GUARDIAN,
    REPLANNER,
    TRAVELLER,
    Performative,
    format_log,
    message,
)

router = APIRouter(prefix="/plans", tags=["plans"])
recommendations_router = APIRouter(prefix="/recommendations", tags=["recommendations"])


def get_weather_client() -> WeatherClient:
    """Dependency provider for WeatherClient."""
    return make_weather_client()


def get_llm_client() -> LLMClient:
    """Dependency provider for LLMClient."""
    return LLMClient(cache=get_cache())


def get_places_client() -> PlacesClient:
    """Dependency provider for PlacesClient."""
    return make_places_client()


class PlanGenerateRequest(BaseModel):
    """Payload to generate an optimized daily itinerary."""

    user_id: str | None = None
    # With a profile, places are ranked by affinity and disliked ones are left out.
    profile_id: uuid.UUID | None = None
    trip_config: dict[str, Any] = Field(default_factory=dict)
    poi_ids: list[str] = Field(default_factory=list)
    pois: list[dict[str, Any]] = Field(default_factory=list)
    locked_ids: list[str] = Field(default_factory=list)
    scores_by_id: dict[str, float] = Field(default_factory=dict)


class ReplanRequest(BaseModel):
    """Live disruption trigger to adapt an existing itinerary."""

    type: Literal["rain", "closure", "delay", "disruption"]
    poi_id: str | None = None
    delay_minutes: int = 30
    # Factor on non-walking travel times during a transport disruption.
    slowdown: float = Field(1.5, ge=1.0, le=5.0)


class StepsUpdateRequest(BaseModel):
    """Update locked or excluded POIs and recalculate the plan."""

    locked_ids: list[str] = Field(default_factory=list)
    excluded_poi_ids: list[str] = Field(default_factory=list)


class PlanResponse(BaseModel):
    """API representation of a generated or updated itinerary plan."""

    plan_id: str
    user_id: str | None = None
    profile_id: str | None = None
    steps: list[dict[str, Any]] = Field(default_factory=list)
    narrative: str = ""
    context: dict[str, Any] = Field(default_factory=dict)
    is_valid: bool = True
    validation_errors: list[str] = Field(default_factory=list)
    replan_reason: str | None = None
    errors: list[str] = Field(default_factory=list)
    # Places the Constraint Guardian refused, with reasons (generation only).
    vetoed: list[dict[str, Any]] = Field(default_factory=list)
    # Hypermedia: what can be done next with this plan.
    links: dict[str, str] = Field(default_factory=dict)


def _links(plan_id: str) -> dict[str, str]:
    url = f"/v1/plans/{plan_id}"
    return {
        "self": url,
        "events": f"{url}/events",
        "messages": f"{url}/messages",
        "calendar": f"{url}/export.ics",
    }


def _record_to_response(record: PlanRecord, errors: list[str] | None = None) -> PlanResponse:
    return PlanResponse(
        plan_id=record.id,
        user_id=record.user_id,
        profile_id=record.profile_id,
        steps=list(record.steps or []),
        narrative=record.narrative or "",
        context=dict(record.context or {}),
        is_valid=record.is_valid,
        validation_errors=list(record.validation_errors or []),
        replan_reason=record.replan_reason,
        errors=errors or [],
        links=_links(record.id),
    )


async def _run_live(
    record: PlanRecord, live_event: dict[str, Any], **clients: Any
) -> dict[str, Any]:
    """Adapt a saved plan through the main graph and copy the result onto the record."""
    conversation = {"conversation_id": uuid.uuid4().hex}
    request = message(conversation, Performative.REQUEST, TRAVELLER, REPLANNER, live_event)
    out = await build_main_graph(**clients).ainvoke(
        {
            "intent": Intent.LIVE.value,
            "trip_config": record.trip_config,
            "pois": record.pois,
            "context": record.context,
            "plan_steps": record.steps,
            "scores_by_id": record.scores_by_id or {},
            "travel_matrix_min": record.travel_matrix_min or [],
            "locked_ids": record.locked_ids or [],
            "excluded_poi_ids": record.excluded_poi_ids or [],
            "live_event": live_event,
            **conversation,
            "messages": [request],
        }
    )
    record.messages = [*(record.messages or []), *out.get("messages", [])]
    record.trip_config = out.get("trip_config", record.trip_config)
    record.steps = out.get("plan_steps", [])
    record.context = out.get("context", {})
    record.travel_matrix_min = out.get("travel_matrix_min", [])
    record.excluded_poi_ids = out.get("excluded_poi_ids", [])
    # A refused request leaves the plan, and so its validity, as they were.
    record.is_valid = bool(out.get("is_valid", record.is_valid))
    record.validation_errors = list(out.get("validation_errors", record.validation_errors or []))
    return out


def _refusal(out: dict[str, Any]) -> str | None:
    """Why the Replanner declined the traveller's request, if it did."""
    for sent in reversed(out.get("messages", [])):
        if sent["sender"] == REPLANNER and sent["receiver"] == TRAVELLER:
            declined = (Performative.REFUSE, Performative.NOT_UNDERSTOOD)
            return sent["content"]["reason"] if sent["performative"] in declined else None
    return None


@router.post("", response_model=PlanResponse, status_code=201)
async def generate_plan(
    payload: PlanGenerateRequest,
    http_response: Response,
    db: Annotated[Session, Depends(get_db)],
    prim_client: Annotated[PrimClient, Depends(get_prim_client)],
    weather_client: Annotated[WeatherClient, Depends(get_weather_client)],
    llm_client: Annotated[LLMClient, Depends(get_llm_client)],
    places_client: Annotated[PlacesClient, Depends(get_places_client)],
    store: StoreDep,
) -> PlanResponse:
    """Plan a day through the main graph (supervisor, ranking, planning) and save it."""
    profile = get_record_or_404(store, payload.profile_id) if payload.profile_id else None
    pois = list(payload.pois)
    if not pois and payload.poi_ids:
        cache = get_cache()
        for pid in payload.poi_ids:
            found = get_poi_by_id(db, pid, cache=cache)
            if found is not None:
                pois.append(found)

    state: dict[str, Any] = {
        "intent": Intent.PLAN.value,
        "trip_config": payload.trip_config,
        "pois": pois,
        "locked_ids": payload.locked_ids,
        "scores_by_id": payload.scores_by_id,
    }
    plan_id = str(uuid.uuid4())
    state["conversation_id"] = plan_id
    state["messages"] = [
        message(
            state, Performative.REQUEST, TRAVELLER, GUARDIAN, {"action": "lock", "poi_id": poi_id}
        )
        for poi_id in payload.locked_ids
    ]
    if profile is not None:
        state["profile"] = profile.profile.model_dump(mode="json")
        state["active_swipe_feedback"] = profile.active_swipe_feedback

    graph = build_main_graph(
        prim_client=prim_client,
        weather_client=weather_client,
        llm_client=llm_client,
        places_client=places_client,
    )
    try:
        out = await graph.ainvoke(state)
    except ValidationError as exc:  # raised by trip intake and ranking
        raise HTTPException(422, f"Invalid trip or POI data: {exc.errors()[0]['msg']}") from exc

    record = PlanRecord(
        id=plan_id,
        user_id=payload.user_id,
        profile_id=str(payload.profile_id) if payload.profile_id else None,
        trip_config=out.get("trip_config", payload.trip_config),
        # Saved in ranked order: the travel matrix is indexed on this list.
        pois=out.get("pois", []),
        scores_by_id=out.get("scores_by_id", {}),
        travel_matrix_min=out.get("travel_matrix_min", []),
        locked_ids=out.get("locked_ids", payload.locked_ids),
        messages=out.get("messages", []),
        excluded_poi_ids=out.get("excluded_poi_ids", []),
        steps=out.get("plan_steps", []),
        context=out.get("context", {}),
        narrative=out.get("narrative", ""),
        is_valid=bool(out.get("is_valid", True)),
        validation_errors=list(out.get("validation_errors", [])),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    http_response.headers["Location"] = f"/v1/plans/{record.id}"
    response = _record_to_response(record, errors=list(out.get("errors", [])))
    response.vetoed = out.get("vetoed", [])
    return response


@router.get("", response_model=list[PlanResponse])
def list_plans(
    db: Annotated[Session, Depends(get_db)],
    user_id: str | None = Query(default=None),
    limit: int = Query(20, ge=1, le=100),
) -> list[PlanResponse]:
    """List persisted itinerary plans, optionally filtered by user_id."""
    stmt = select(PlanRecord).order_by(PlanRecord.created_at.desc()).limit(limit)
    if user_id:
        stmt = stmt.where(PlanRecord.user_id == user_id)
    rows = db.scalars(stmt).all()
    return [_record_to_response(row) for row in rows]


@router.get("/{plan_id}", response_model=PlanResponse)
def get_plan(plan_id: str, db: Annotated[Session, Depends(get_db)]) -> PlanResponse:
    """Retrieve a persisted itinerary plan by ID."""
    record = db.get(PlanRecord, plan_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Plan not found")
    return _record_to_response(record)


@router.delete("/{plan_id}", status_code=204)
def delete_plan(plan_id: str, db: Annotated[Session, Depends(get_db)]) -> Response:
    """Delete a persisted itinerary plan."""
    record = db.get(PlanRecord, plan_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Plan not found")
    db.delete(record)
    db.commit()
    return Response(status_code=204)


@router.post(
    "/{plan_id}/events",
    response_model=PlanResponse,
    responses={409: {"description": "The Replanner refused the request"}},
)
async def replan(
    plan_id: str,
    payload: ReplanRequest,
    db: Annotated[Session, Depends(get_db)],
    prim_client: Annotated[PrimClient, Depends(get_prim_client)],
    weather_client: Annotated[WeatherClient, Depends(get_weather_client)],
    llm_client: Annotated[LLMClient, Depends(get_llm_client)],
) -> PlanResponse:
    """Trigger the Live subgraph to adapt an itinerary after rain, closure, or delay."""
    record = db.get(PlanRecord, plan_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Plan not found")

    out = await _run_live(
        record,
        payload.model_dump(exclude_none=True, exclude_unset=True),
        prim_client=prim_client,
        weather_client=weather_client,
        llm_client=llm_client,
    )
    refusal = _refusal(out)
    if refusal:
        db.commit()  # the refusal stays in the message log
        raise HTTPException(409, f"Refused: {refusal}")

    reason = await explain_replan(out, llm_client=llm_client)
    narr_out = await run_narrator({**out, "trip_config": record.trip_config}, llm_client=llm_client)

    record.replan_reason = reason
    record.narrative = narr_out.get("narrative", record.narrative)
    db.commit()
    db.refresh(record)
    return _record_to_response(record, errors=list(out.get("errors", [])))


@router.patch("/{plan_id}", response_model=PlanResponse)
async def update_steps_and_recalculate(
    plan_id: str,
    payload: StepsUpdateRequest,
    db: Annotated[Session, Depends(get_db)],
    prim_client: Annotated[PrimClient, Depends(get_prim_client)],
    weather_client: Annotated[WeatherClient, Depends(get_weather_client)],
    llm_client: Annotated[LLMClient, Depends(get_llm_client)],
) -> PlanResponse:
    """Lock/exclude steps and recalculate the itinerary through the live path."""
    record = db.get(PlanRecord, plan_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Plan not found")

    record.locked_ids = payload.locked_ids
    record.excluded_poi_ids = payload.excluded_poi_ids
    out = await _run_live(
        record,
        {"type": "edit"},
        prim_client=prim_client,
        weather_client=weather_client,
        llm_client=llm_client,
    )
    narr = await run_narrator(
        {**out, "trip_config": record.trip_config}, llm_client=llm_client
    )
    record.narrative = narr.get("narrative", record.narrative)
    db.commit()
    db.refresh(record)
    return _record_to_response(record, errors=list(out.get("errors", [])))


@router.get("/{plan_id}/messages")
def get_plan_messages(
    plan_id: str,
    db: Annotated[Session, Depends(get_db)],
    format: Literal["json", "text"] = "json",
) -> Response:
    """The messages the agents exchanged about this plan (``format=text`` to read)."""
    record = db.get(PlanRecord, plan_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Plan not found")
    if format == "text":
        return Response(format_log(record.messages or []), media_type="text/plain; charset=utf-8")
    return JSONResponse(record.messages or [])


@router.get("/{plan_id}/export.ics")
def export_plan_ics(plan_id: str, db: Annotated[Session, Depends(get_db)]) -> Response:
    """Export the itinerary as an iCalendar (.ics) file (UC8)."""
    record = db.get(PlanRecord, plan_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Plan not found")

    date_str = str((record.trip_config or {}).get("date") or datetime.now(UTC).date().isoformat())
    ymd = date_str.replace("-", "")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//ZigZag-IDF//Itinerary//FR",
    ]
    for idx, step in enumerate(record.steps or [], start=1):
        start_hhmm = str(step.get("start_time", "09:00")).replace(":", "")
        end_hhmm = str(step.get("end_time", "10:00")).replace(":", "")
        summary = str(step.get("name") or step.get("poi_id") or f"Step {idx}")
        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:{record.id}-{idx}@zigzag-idf",
                f"DTSTART:{ymd}T{start_hhmm}00",
                f"DTEND:{ymd}T{end_hhmm}00",
                f"SUMMARY:{summary}",
                "END:VEVENT",
            ]
        )
    lines.append("END:VCALENDAR")
    ics_body = "\r\n".join(lines) + "\r\n"
    return Response(
        content=ics_body,
        media_type="text/calendar",
        headers={"Content-Disposition": f'attachment; filename="zigzag-{record.id}.ics"'},
    )


@router.get("/{plan_id}/export.json")
def export_plan_json(plan_id: str, db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    """Export full itinerary bundle as JSON for offline mode (UC8)."""
    record = db.get(PlanRecord, plan_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Plan not found")
    return {
        "plan_id": record.id,
        "user_id": record.user_id,
        "trip_config": record.trip_config,
        "steps": record.steps,
        "pois": record.pois,
        "context": record.context,
        "narrative": record.narrative,
        "replan_reason": record.replan_reason,
    }


@recommendations_router.get("")
async def now_mode(
    db: Annotated[Session, Depends(get_db)],
    weather_client: Annotated[WeatherClient, Depends(get_weather_client)],
    prim_client: Annotated[PrimClient, Depends(get_prim_client)],
    latitude: float = Query(48.8566, ge=-90.0, le=90.0),
    longitude: float = Query(2.3522, ge=-180.0, le=180.0),
    radius_m: float = Query(1500.0, gt=0.0, le=10_000.0),
    duration_minutes: int = Query(120, ge=15, le=720),
    dietary: Annotated[list[str] | None, Query()] = None,
    require_pmr: bool = False,
    limit: int = Query(5, ge=1, le=20),
) -> dict[str, Any]:
    """Recommend immediate nearby POIs for the next 2 hours based on weather & location."""
    weather = await weather_client.get_daily_forecast(
        latitude=latitude, longitude=longitude
    )
    candidates = search_pois(
        db,
        latitude=latitude,
        longitude=longitude,
        radius_m=radius_m,
        dietary_constraints=dietary or None,
        require_pmr=require_pmr,
        indoor_only=weather.is_rainy,
        limit=limit * 2,
        cache=get_cache(),
    )

    recommendations: list[dict[str, Any]] = []
    for poi in candidates:
        duration = int(poi.get("typical_duration_min", 60))
        journey = await prim_client.search_journey(
            origin_lat=latitude,
            origin_lon=longitude,
            dest_lat=float(poi["latitude"]),
            dest_lon=float(poi["longitude"]),
            wheelchair=require_pmr,
        )
        if journey.duration_minutes + duration <= duration_minutes:
            recommendations.append(
                {
                    "poi": poi,
                    "travel_minutes": journey.duration_minutes,
                    "travel_source": journey.source,
                    "is_fallback": journey.is_fallback,
                }
            )
        if len(recommendations) >= limit:
            break

    return {
        "weather": weather.model_dump(mode="json"),
        "recommendations": recommendations,
    }
