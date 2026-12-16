"""Profile storage behind a small interface, so the database can replace memory later."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from threading import Lock
from typing import Any, Protocol
from uuid import UUID

from shared.schemas.profile import Profile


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


class ProfileStore(Protocol):
    def get(self, profile_id: UUID) -> ProfileRecord | None: ...

    def save(self, record: ProfileRecord) -> None: ...

    def exclusive(self) -> Any:
        """Context manager serialising read-modify-write cycles on profiles."""
        ...


class InMemoryProfileStore:
    """Process-local store for development and tests; data is lost on restart."""

    def __init__(self) -> None:
        self._records: dict[UUID, ProfileRecord] = {}
        self._lock = Lock()

    def get(self, profile_id: UUID) -> ProfileRecord | None:
        return self._records.get(profile_id)

    def save(self, record: ProfileRecord) -> None:
        self._records[record.profile.profile_id] = record

    @contextmanager
    def exclusive(self) -> Iterator[None]:
        with self._lock:
            yield


_store = InMemoryProfileStore()


def get_profile_store() -> ProfileStore:
    """FastAPI dependency; override it in tests or swap it for a database store."""
    return _store
