from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from evaluation.metrics import (
    ProductIndicators,
    is_onboarding_complete,
    load_product_indicators,
    onboarding_completion_rate,
    persona_ranking_report,
    positive_swipe_rate_after,
    precision_at_k,
    product_indicators,
)
from evaluation.personas.catalog import ADJECTIVES_ONLY, MAIN_PERSONAS, NEUTRAL, SKIPPER, Persona
from personalization.profiling import build_questionnaire_profile
from shared.constants import Trait
from shared.schemas.profile import Profile, TraitEstimate
from shared.schemas.swipe import SwipeAction, SwipeEvent

_T0 = datetime(2026, 6, 1, tzinfo=UTC)


def _profile(persona: Persona) -> Profile:
    return build_questionnaire_profile(persona.answers)[0]


def _swipe(profile: Profile, action: SwipeAction, after: timedelta) -> SwipeEvent:
    return SwipeEvent(
        profile_id=profile.profile_id,
        poi_id=f"poi-{uuid4()}",
        action=action,
        created_at=profile.created_at + after,
    )


def test_onboarding_is_complete_when_every_trait_is_known() -> None:
    assert is_onboarding_complete(_profile(NEUTRAL))
    # Skipped scenarios lower confidence but every trait is still known.
    assert is_onboarding_complete(_profile(ADJECTIVES_ONLY))
    assert not is_onboarding_complete(_profile(SKIPPER))
    partial = Profile(traits={Trait.COMFORT: TraitEstimate(score=0.5, confidence=1.0)})
    assert not is_onboarding_complete(partial)


def test_onboarding_completion_rate() -> None:
    profiles = [_profile(p) for p in MAIN_PERSONAS] + [_profile(SKIPPER)]

    assert onboarding_completion_rate(profiles) == pytest.approx(4 / 5)
    assert onboarding_completion_rate([]) is None


def test_positive_swipe_rate_counts_only_swipes_from_day_three() -> None:
    profile = Profile(created_at=_T0, updated_at=_T0)
    swipes = [
        _swipe(profile, SwipeAction.NEGATIVE, timedelta(hours=1)),  # too early
        _swipe(profile, SwipeAction.NEGATIVE, timedelta(days=2, hours=23)),  # too early
        _swipe(profile, SwipeAction.POSITIVE, timedelta(days=3)),
        _swipe(profile, SwipeAction.PASS, timedelta(days=4)),
        _swipe(profile, SwipeAction.NEGATIVE, timedelta(days=5)),
        _swipe(profile, SwipeAction.POSITIVE, timedelta(days=6)),
    ]
    orphan = SwipeEvent(profile_id=uuid4(), poi_id="x", action=SwipeAction.NEGATIVE, created_at=_T0)

    rate = positive_swipe_rate_after(swipes + [orphan], {profile.profile_id: profile})

    assert rate == pytest.approx(2 / 4)  # passes count, orphan ignored
    assert positive_swipe_rate_after(swipes[:2], {profile.profile_id: profile}) is None


def test_targets_are_strict_and_unknown_when_unmeasurable() -> None:
    assert ProductIndicators(10, 5, 0.9, 0.4).targets_met == {
        "onboarding_completion": True,
        "positive_swipe_rate": False,
    }
    assert product_indicators([], []).targets_met == {
        "onboarding_completion": None,
        "positive_swipe_rate": None,
    }


def test_precision_at_k() -> None:
    assert precision_at_k(["a", "b", "c", "d"], {"a", "c"}, k=2) == 0.5
    assert precision_at_k(["a"], {"a"}, k=5) == 1.0
    assert precision_at_k([], {"a"}, k=5) is None


@pytest.mark.parametrize(
    "quality", persona_ranking_report(), ids=[p.persona_id for p in MAIN_PERSONAS]
)
def test_personalized_ranking_beats_the_discovery_order(quality) -> None:
    assert quality.relevant_count > 0
    assert quality.lift is not None and quality.lift > 0


def test_indicators_load_from_the_profile_tables() -> None:
    sqlalchemy = pytest.importorskip("sqlalchemy")
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from backend.app.db.models.profile import SwipeEventRecord, UserProfileRecord
    from backend.app.services.profile_store import ProfileRecord, SqlProfileStore

    engine = sqlalchemy.create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    UserProfileRecord.metadata.create_all(
        engine, tables=[UserProfileRecord.__table__, SwipeEventRecord.__table__]
    )
    session_factory = sessionmaker(bind=engine)
    store = SqlProfileStore(session_factory)

    complete = _profile(NEUTRAL)
    store.save(ProfileRecord(profile=complete, questionnaire_baseline={}))
    store.save(ProfileRecord(profile=_profile(SKIPPER), questionnaire_baseline={}))
    store.save(
        ProfileRecord(profile=complete, questionnaire_baseline={}, version=1),
        swipe_event=_swipe(complete, SwipeAction.POSITIVE, timedelta(days=3)),
    )

    indicators = load_product_indicators(session_factory)

    assert indicators.profile_count == 2 and indicators.swipe_count == 1
    assert indicators.onboarding_completion_rate == 0.5
    assert indicators.positive_swipe_rate_after_3_days == 1.0
