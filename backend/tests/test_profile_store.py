from dataclasses import replace
from uuid import uuid4

import pytest

from backend.app.services.profile_store import (
    InMemoryProfileStore,
    ProfileConflictError,
    ProfileRecord,
    SqlProfileStore,
)
from shared.constants import Trait
from shared.schemas.profile import Profile, TraitEstimate
from shared.schemas.swipe import SwipeAction, SwipeEvent


def _sqlite_store() -> SqlProfileStore:
    sqlalchemy = pytest.importorskip("sqlalchemy")
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from backend.app.db.models.profile import SwipeEventRecord, UserProfileRecord

    engine = sqlalchemy.create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    # Only the profile tables: the other models need PostGIS.
    UserProfileRecord.metadata.create_all(
        engine, tables=[UserProfileRecord.__table__, SwipeEventRecord.__table__]
    )
    return SqlProfileStore(sessionmaker(bind=engine))


@pytest.fixture(params=["memory", "sql"])
def store(request: pytest.FixtureRequest):
    return InMemoryProfileStore() if request.param == "memory" else _sqlite_store()


def new_record() -> ProfileRecord:
    profile = Profile(traits={Trait.COMFORT: TraitEstimate(score=0.4, confidence=0.5)})
    return ProfileRecord(
        profile=profile,
        questionnaire_baseline={"comfort": {"score": 0.4, "confidence": 0.5}},
    )


def swipe_event(record: ProfileRecord, action: SwipeAction = SwipeAction.POSITIVE) -> SwipeEvent:
    return SwipeEvent(
        profile_id=record.profile.profile_id, poi_id="poi-1", action=action, poi_tags=["quiet"]
    )


def test_round_trip(store) -> None:
    record = new_record()
    store.save(record)

    loaded = store.get(record.profile.profile_id)

    assert loaded.profile == record.profile
    assert loaded.questionnaire_baseline == record.questionnaire_baseline
    assert loaded.version == 1
    assert store.get(uuid4()) is None


def test_updates_bump_the_version_and_keep_all_fields(store) -> None:
    record = new_record()
    store.save(record)
    loaded = store.get(record.profile.profile_id)
    updated = replace(
        loaded,
        active_swipe_feedback={"poi-1": {"direction": "positive", "poi_tags": ["quiet"]}},
        passed_poi_ids=frozenset({"poi-2"}),
    )

    store.save(updated)
    reloaded = store.get(record.profile.profile_id)

    assert reloaded.version == 2
    assert reloaded.active_swipe_feedback == updated.active_swipe_feedback
    assert reloaded.passed_poi_ids == {"poi-2"}


def test_stale_write_is_rejected(store) -> None:
    record = new_record()
    store.save(record)
    first = store.get(record.profile.profile_id)
    second = store.get(record.profile.profile_id)

    store.save(replace(first, passed_poi_ids=frozenset({"a"})))

    with pytest.raises(ProfileConflictError):
        store.save(replace(second, passed_poi_ids=frozenset({"b"})))
    assert store.get(record.profile.profile_id).passed_poi_ids == {"a"}


def test_creating_an_existing_profile_is_a_conflict(store) -> None:
    record = new_record()
    store.save(record)

    with pytest.raises(ProfileConflictError):
        store.save(record)


def test_swipe_events_are_recorded_once(store) -> None:
    record = new_record()
    store.save(record)
    event = swipe_event(record)

    store.save(store.get(record.profile.profile_id), event)
    loaded = store.get(record.profile.profile_id)

    assert loaded.processed_event_ids == {event.event_id}
    with pytest.raises(ProfileConflictError):
        store.save(loaded, event)
