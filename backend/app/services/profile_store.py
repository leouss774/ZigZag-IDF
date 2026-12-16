"""Profile storage: PostgreSQL in the app, memory in tests, behind one interface."""

from dataclasses import dataclass, field, replace
from functools import lru_cache
from threading import Lock
from typing import Any, Protocol
from uuid import UUID

from shared.schemas.profile import Profile
from shared.schemas.swipe import SwipeEvent


class ProfileConflictError(Exception):
    """The profile changed since it was read; re-read it and retry."""


@dataclass(frozen=True)
class ProfileRecord:
    """A profile with the evidence needed to recompute it."""

    profile: Profile
    questionnaire_baseline: dict[str, dict[str, float]] = field(default_factory=dict)
    active_swipe_feedback: dict[str, dict[str, Any]] = field(default_factory=dict)
    # Passed POIs carry no signal but should not be shown again.
    passed_poi_ids: frozenset[str] = frozenset()
    # Swipe event IDs already applied, so a retried request is a no-op.
    processed_event_ids: frozenset[UUID] = frozenset()
    # Version read from the store; 0 means not saved yet.
    version: int = 0


class ProfileStore(Protocol):
    def get(self, profile_id: UUID) -> ProfileRecord | None: ...

    def save(self, record: ProfileRecord, swipe_event: SwipeEvent | None = None) -> None:
        """Save if the stored version still matches ``record.version``, else raise
        ``ProfileConflictError``. ``swipe_event`` is appended to the swipe history."""
        ...


class InMemoryProfileStore:
    """Process-local store for tests; data is lost on restart."""

    def __init__(self) -> None:
        self._records: dict[UUID, ProfileRecord] = {}
        self._lock = Lock()

    def get(self, profile_id: UUID) -> ProfileRecord | None:
        return self._records.get(profile_id)

    def save(self, record: ProfileRecord, swipe_event: SwipeEvent | None = None) -> None:
        profile_id = record.profile.profile_id
        with self._lock:
            stored = self._records.get(profile_id)
            if (stored.version if stored else 0) != record.version:
                raise ProfileConflictError(str(profile_id))
            processed = record.processed_event_ids
            if swipe_event is not None:
                if stored and swipe_event.event_id in stored.processed_event_ids:
                    raise ProfileConflictError(str(profile_id))
                processed |= {swipe_event.event_id}
            self._records[profile_id] = replace(
                record, processed_event_ids=processed, version=record.version + 1
            )


class SqlProfileStore:
    """PostgreSQL-backed store; optimistic locking makes it safe across workers."""

    def __init__(self, session_factory: Any) -> None:
        self._session_factory = session_factory

    def get(self, profile_id: UUID) -> ProfileRecord | None:
        from sqlalchemy import select

        from backend.app.db.models.profile import SwipeEventRecord, UserProfileRecord

        with self._session_factory() as session:
            row = session.get(UserProfileRecord, profile_id)
            if row is None:
                return None
            event_ids = session.scalars(
                select(SwipeEventRecord.event_id).where(SwipeEventRecord.profile_id == profile_id)
            ).all()
            return ProfileRecord(
                profile=Profile.model_validate(row.profile),
                questionnaire_baseline=row.questionnaire_baseline,
                active_swipe_feedback=row.active_swipe_feedback,
                passed_poi_ids=frozenset(row.passed_poi_ids),
                processed_event_ids=frozenset(event_ids),
                version=row.version,
            )

    def save(self, record: ProfileRecord, swipe_event: SwipeEvent | None = None) -> None:
        from sqlalchemy.exc import IntegrityError
        from sqlalchemy.orm.exc import StaleDataError

        from backend.app.db.models.profile import SwipeEventRecord, UserProfileRecord

        profile = record.profile
        values = {
            "profile": profile.model_dump(mode="json"),
            "questionnaire_baseline": record.questionnaire_baseline,
            "active_swipe_feedback": record.active_swipe_feedback,
            "passed_poi_ids": sorted(record.passed_poi_ids),
            "created_at": profile.created_at,
            "updated_at": profile.updated_at,
        }
        try:
            with self._session_factory() as session, session.begin():
                row = session.get(UserProfileRecord, profile.profile_id)
                if (row.version if row else 0) != record.version:
                    raise ProfileConflictError(str(profile.profile_id))
                if row is None:
                    session.add(UserProfileRecord(profile_id=profile.profile_id, **values))
                else:
                    for name, value in values.items():
                        setattr(row, name, value)
                if swipe_event is not None:
                    # Flush the profile first so the event's foreign key resolves.
                    session.flush()
                    session.add(
                        SwipeEventRecord(
                            event_id=swipe_event.event_id,
                            profile_id=profile.profile_id,
                            poi_id=swipe_event.poi_id,
                            action=swipe_event.action.value,
                            poi_tags=swipe_event.poi_tags,
                            created_at=swipe_event.created_at,
                        )
                    )
        except (StaleDataError, IntegrityError) as exc:
            # Concurrent update, concurrent creation, or the same event saved twice.
            raise ProfileConflictError(str(profile.profile_id)) from exc


@lru_cache(maxsize=1)
def get_profile_store() -> ProfileStore:
    """FastAPI dependency; tests override it with an ``InMemoryProfileStore``."""
    # Imported lazily: the session module reads database settings at import time.
    from backend.app.db.session import SessionLocal

    return SqlProfileStore(SessionLocal)
