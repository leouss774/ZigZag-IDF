"""User profile routes: questionnaire, profile creation, retake and lookup."""

from dataclasses import replace
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel

from agents.graph.subgraphs.onboarding import build_onboarding_subgraph
from backend.app.services.profile_store import (
    ProfileConflictError,
    ProfileRecord,
    ProfileStore,
    get_profile_store,
)
from personalization.learning import DEFAULT_BASE_STEP
from personalization.questionnaire import QUESTIONNAIRE, QuestionKind
from shared.schemas.profile import Profile, QuestionnaireSubmission
from shared.schemas.swipe import SwipeEvent

router = APIRouter(prefix="/profiles", tags=["profiles"])
questionnaire_router = APIRouter(prefix="/questionnaire", tags=["profiles"])

_onboarding = build_onboarding_subgraph(base_step=DEFAULT_BASE_STEP)


class QuestionView(BaseModel):
    question_id: str
    text: str
    kind: QuestionKind


class QuestionnaireView(BaseModel):
    questions: list[QuestionView]
    scale_min: int = 1
    scale_max: int = 5


class ProfileResponse(BaseModel):
    profile: Profile
    completion: float


StoreDep = Annotated[ProfileStore, Depends(get_profile_store)]


def profile_response(profile: Profile) -> ProfileResponse:
    return ProfileResponse(profile=profile, completion=profile.completion)


def _run_onboarding(
    submission: QuestionnaireSubmission, record: ProfileRecord | None
) -> ProfileRecord:
    state: dict = {"questionnaire_answers": submission.answers}
    if record is not None:
        state |= {
            "profile": record.profile.model_dump(mode="json"),
            "active_swipe_feedback": record.active_swipe_feedback,
        }
    try:
        result = _onboarding.invoke(state)
    except ValueError as exc:  # e.g. unknown question IDs
        raise HTTPException(422, str(exc)) from exc
    profile = Profile.model_validate(result["profile"])
    baseline = result["questionnaire_baseline"]
    if record is None:
        return ProfileRecord(profile=profile, questionnaire_baseline=baseline)
    return replace(record, profile=profile, questionnaire_baseline=baseline)


def get_record_or_404(store: ProfileStore, profile_id: UUID) -> ProfileRecord:
    record = store.get(profile_id)
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not found")
    return record


def save_or_409(
    store: ProfileStore, record: ProfileRecord, swipe_event: SwipeEvent | None = None
) -> None:
    try:
        store.save(record, swipe_event)
    except ProfileConflictError as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Profile was modified concurrently; retry"
        ) from exc


@questionnaire_router.get("", response_model=QuestionnaireView)
def get_questionnaire() -> QuestionnaireView:
    """Questions to display; trait mappings stay server-side to avoid steering answers."""
    return QuestionnaireView(
        questions=[
            QuestionView(question_id=q.question_id, text=q.text, kind=q.kind) for q in QUESTIONNAIRE
        ]
    )


@router.post("", response_model=ProfileResponse, status_code=status.HTTP_201_CREATED)
def create_profile(
    submission: QuestionnaireSubmission, store: StoreDep, response: Response
) -> ProfileResponse:
    """Create a profile from questionnaire answers."""
    record = _run_onboarding(submission, None)
    save_or_409(store, record)
    response.headers["Location"] = f"/v1/profiles/{record.profile.profile_id}"
    return profile_response(record.profile)


@router.get("/{profile_id}", response_model=ProfileResponse)
def get_profile(profile_id: UUID, store: StoreDep) -> ProfileResponse:
    return profile_response(get_record_or_404(store, profile_id).profile)


@router.put("/{profile_id}/questionnaire", response_model=ProfileResponse)
def retake_questionnaire(
    profile_id: UUID, submission: QuestionnaireSubmission, store: StoreDep
) -> ProfileResponse:
    """Replace the questionnaire baseline; active swipe feedback is replayed on it."""
    record = _run_onboarding(submission, get_record_or_404(store, profile_id))
    save_or_409(store, record)
    return profile_response(record.profile)
