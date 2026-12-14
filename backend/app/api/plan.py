"""Routes de planification, replanification temps réel, mode Maintenant et export."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from agents.graph.subgraphs.live import build_live_subgraph
from agents.graph.subgraphs.planning import build_planning_subgraph
from agents.llm.client import LLMClient
from agents.nodes.dining import run_dining
from agents.nodes.narrator import run_narrator
from agents.nodes.optimizer import run_optimizer
from agents.nodes.poi_discovery import run_poi_discovery
from agents.nodes.replanner import explain_replan
from agents.nodes.validator import run_validator
from agents.tools.places_client import PlacesClient
from agents.tools.prim_client import PrimClient
from agents.tools.weather_client import WeatherClient
from backend.app.api.transport import get_prim_client
from backend.app.core.cache import get_cache
from backend.app.db.models.plan import PlanRecord
from backend.app.db.repositories.poi_repo import get_poi_by_id, search_pois
from backend.app.db.session import SessionLocal, get_db

router = APIRouter(prefix="/plan", tags=["plan"])


def get_weather_client() -> WeatherClient:
    """Dependency provider for WeatherClient."""
    return WeatherClient(cache=get_cache())


def get_llm_client() -> LLMClient:
    """Dependency provider for LLMClient."""
    return LLMClient(cache=get_cache())


def get_places_client() -> PlacesClient:
    """Dependency provider for PlacesClient."""
    return PlacesClient(session_factory=SessionLocal, cache=get_cache())


class PlanGenerateRequest(BaseModel):
    """Payload to generate an optimized daily itinerary."""

    user_id: str | None = None
    trip_config: dict[str, Any] = Field(default_factory=dict)
    poi_ids: list[str] = Field(default_factory=list)
    pois: list[dict[str, Any]] = Field(default_factory=list)
    locked_ids: list[str] = Field(default_factory=list)
    scores_by_id: dict[str, float] = Field(default_factory=dict)


class ReplanRequest(BaseModel):
    """Live disruption trigger to adapt an existing itinerary."""

    type: Literal["rain", "closure", "delay"]
    poi_id: str | None = None
    delay_minutes: int = 30


class StepsUpdateRequest(BaseModel):
    """Update locked or excluded POIs and recalculate the plan."""

    locked_ids: list[str] = Field(default_factory=list)
    excluded_poi_ids: list[str] = Field(default_factory=list)


class NowModeRequest(BaseModel):
    """Query for immediate nearby activities in the next 2 hours (UC6)."""

    latitude: float = 48.8566
    longitude: float = 2.3522
    radius_m: float = 1500.0
    duration_minutes: int = 120
    dietary: list[str] = Field(default_factory=list)
    require_pmr: bool = False
    limit: int = 5


class PlanResponse(BaseModel):
    """API representation of a generated or updated itinerary plan."""

    plan_id: str
    user_id: str | None = None
    steps: list[dict[str, Any]] = Field(default_factory=list)
    narrative: str = ""
    context: dict[str, Any] = Field(default_factory=dict)
    is_valid: bool = True
    validation_errors: list[str] = Field(default_factory=list)
    replan_reason: str | None = None
    errors: list[str] = Field(default_factory=list)


def _record_to_response(record: PlanRecord, errors: list[str] | None = None) -> PlanResponse:
    return PlanResponse(
        plan_id=record.id,
        user_id=record.user_id,
        steps=list(record.steps or []),
        narrative=record.narrative or "",
        context=dict(record.context or {}),
        is_valid=record.is_valid,
        validation_errors=list(record.validation_errors or []),
        replan_reason=record.replan_reason,
        errors=errors or [],
    )


@router.post("/generate", response_model=PlanResponse)
async def generate_plan(
    payload: PlanGenerateRequest,
    db: Annotated[Session, Depends(get_db)],
    prim_client: Annotated[PrimClient, Depends(get_prim_client)],
    weather_client: Annotated[WeatherClient, Depends(get_weather_client)],
    llm_client: Annotated[LLMClient, Depends(get_llm_client)],
    places_client: Annotated[PlacesClient, Depends(get_places_client)],
) -> PlanResponse:
    """Run the Planning subgraph and persist the resulting daily itinerary."""
    pois = list(payload.pois)
    if not pois and payload.poi_ids:
        cache = get_cache()
        for pid in payload.poi_ids:
            found = get_poi_by_id(db, pid, cache=cache)
            if found is not None:
                pois.append(found)
    if not pois:
        seed_state = {"trip_config": payload.trip_config, "pois": []}
        disc = run_poi_discovery(seed_state, places_client=places_client)
        din = run_dining({**seed_state, **disc}, places_client=places_client)
        pois = din["pois"]

    graph = build_planning_subgraph(
        prim_client=prim_client,
        weather_client=weather_client,
        llm_client=llm_client,
    )
    out = await graph.ainvoke(
        {
            "trip_config": payload.trip_config,
            "pois": pois,
            "locked_ids": payload.locked_ids,
            "scores_by_id": payload.scores_by_id,
        }
    )

    plan_id = str(uuid.uuid4())
    record = PlanRecord(
        id=plan_id,
        user_id=payload.user_id,
        trip_config=payload.trip_config,
        pois=pois,
        steps=out.get("plan_steps", []),
        context=out.get("context", {}),
        narrative=out.get("narrative", ""),
        is_valid=bool(out.get("is_valid", True)),
        validation_errors=list(out.get("validation_errors", [])),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return _record_to_response(record, errors=list(out.get("errors", [])))


@router.post("/now")
async def now_mode(
    payload: NowModeRequest,
    db: Annotated[Session, Depends(get_db)],
    weather_client: Annotated[WeatherClient, Depends(get_weather_client)],
    prim_client: Annotated[PrimClient, Depends(get_prim_client)],
) -> dict[str, Any]:
    """Recommend immediate nearby POIs for the next 2 hours based on weather & location."""
    weather = await weather_client.get_daily_forecast(
        latitude=payload.latitude, longitude=payload.longitude
    )
    candidates = search_pois(
        db,
        latitude=payload.latitude,
        longitude=payload.longitude,
        radius_m=payload.radius_m,
        dietary_constraints=payload.dietary or None,
        require_pmr=payload.require_pmr,
        indoor_only=weather.is_rainy,
        limit=payload.limit * 2,
        cache=get_cache(),
    )

    recommendations: list[dict[str, Any]] = []
    for poi in candidates:
        duration = int(poi.get("typical_duration_min", 60))
        journey = await prim_client.search_journey(
            origin_lat=payload.latitude,
            origin_lon=payload.longitude,
            dest_lat=float(poi["latitude"]),
            dest_lon=float(poi["longitude"]),
            wheelchair=payload.require_pmr,
        )
        if journey.duration_minutes + duration <= payload.duration_minutes:
            recommendations.append(
                {
                    "poi": poi,
                    "travel_minutes": journey.duration_minutes,
                    "travel_source": journey.source,
                    "is_fallback": journey.is_fallback,
                }
            )
        if len(recommendations) >= payload.limit:
            break

    return {
        "weather": weather.model_dump(mode="json"),
        "recommendations": recommendations,
    }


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


@router.post("/{plan_id}/replan", response_model=PlanResponse)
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

    live_graph = build_live_subgraph(
        prim_client=prim_client,
        weather_client=weather_client,
    )
    out = await live_graph.ainvoke(
        {
            "trip_config": record.trip_config,
            "pois": record.pois,
            "context": record.context,
            "plan_steps": record.steps,
            "live_event": payload.model_dump(exclude_none=True),
        }
    )

    reason = await explain_replan(out, llm_client=llm_client)
    narr_out = await run_narrator({**out, "trip_config": record.trip_config}, llm_client=llm_client)

    record.steps = out.get("plan_steps", [])
    record.context = out.get("context", {})
    record.is_valid = bool(out.get("is_valid", True))
    record.validation_errors = list(out.get("validation_errors", []))
    record.replan_reason = reason
    record.narrative = narr_out.get("narrative", record.narrative)
    db.commit()
    db.refresh(record)
    return _record_to_response(record, errors=list(out.get("errors", [])))


@router.patch("/{plan_id}/steps", response_model=PlanResponse)
async def update_steps_and_recalculate(
    plan_id: str,
    payload: StepsUpdateRequest,
    db: Annotated[Session, Depends(get_db)],
    llm_client: Annotated[LLMClient, Depends(get_llm_client)],
) -> PlanResponse:
    """Lock/exclude steps and deterministically recalculate the itinerary."""
    record = db.get(PlanRecord, plan_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Plan not found")

    state: dict[str, Any] = {
        "trip_config": record.trip_config,
        "pois": record.pois,
        "context": record.context,
        "locked_ids": payload.locked_ids,
        "excluded_poi_ids": payload.excluded_poi_ids,
    }
    opt = run_optimizer(state)
    val = run_validator({**state, **opt})
    narr = await run_narrator({**state, **opt, **val}, llm_client=llm_client)

    record.steps = opt["plan_steps"]
    record.is_valid = bool(val["is_valid"])
    record.validation_errors = list(val["validation_errors"])
    record.narrative = narr.get("narrative", record.narrative)
    db.commit()
    db.refresh(record)
    return _record_to_response(record)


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
