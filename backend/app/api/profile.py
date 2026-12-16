"""User profile routes: questionnaire, profile creation, retake and lookup."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from agents.graph.subgraphs.onboarding import build_onboarding_subgraph
from backend.app.services.profile_store import ProfileRecord, ProfileStore, get_profile_store
from personalization.learning import DEFAULT_BASE_STEP
from personalization.questionnaire import QUESTIONNAIRE, QuestionKind
from shared.schemas.profile import Profile, QuestionnaireSubmission

router = APIRouter(prefix="/profile", tags=["profile"])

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


def _response(profile: Profile) -> ProfileResponse:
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
    return ProfileRecord(
        profile=Profile.model_validate(result["profile"]),
        questionnaire_baseline=result["questionnaire_baseline"],
        active_swipe_feedback=record.active_swipe_feedback if record else {},
    )


def _get_or_404(store: ProfileStore, profile_id: UUID) -> ProfileRecord:
    record = store.get(profile_id)
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not found")
    return record


@router.get("/questionnaire", response_model=QuestionnaireView)
def get_questionnaire() -> QuestionnaireView:
    """Questions to display; trait mappings stay server-side to avoid steering answers."""
    return QuestionnaireView(
        questions=[
            QuestionView(question_id=q.question_id, text=q.text, kind=q.kind) for q in QUESTIONNAIRE
        ]
    )


@router.post("", response_model=ProfileResponse, status_code=status.HTTP_201_CREATED)
def create_profile(submission: QuestionnaireSubmission, store: StoreDep) -> ProfileResponse:
    """Create a profile from questionnaire answers."""
    record = _run_onboarding(submission, None)
    store.save(record)
    return _response(record.profile)


@router.get("/{profile_id}", response_model=ProfileResponse)
def get_profile(profile_id: UUID, store: StoreDep) -> ProfileResponse:
    return _response(_get_or_404(store, profile_id).profile)


@router.put("/{profile_id}/questionnaire", response_model=ProfileResponse)
def retake_questionnaire(
    profile_id: UUID, submission: QuestionnaireSubmission, store: StoreDep
) -> ProfileResponse:
    """Replace the questionnaire baseline; active swipe feedback is replayed on it."""
    with store.exclusive():
        record = _run_onboarding(submission, _get_or_404(store, profile_id))
        store.save(record)
    return _response(record.profile)
