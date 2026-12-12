"""Shared ingestion helpers: department extraction, rate limiting, and stats."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass

from data.models import IDF_DEPARTMENTS


@dataclass
class IngestionStats:
    """Counters returned by an ingestion run."""

    source: str
    fetched: int = 0
    accepted: int = 0
    skipped: int = 0
    errors: int = 0


def extract_idf_department(
    postal_code: str | None = None,
    department_hint: str | None = None,
) -> str | None:
    """Resolve an Île-de-France department code (75, 77, 78, 91, 92, 93, 94, 95)."""
    if department_hint:
        cleaned = department_hint.strip().upper().removeprefix("FR-")
        if cleaned in IDF_DEPARTMENTS:
            return cleaned
    if postal_code:
        digits = "".join(ch for ch in postal_code if ch.isdigit())
        if len(digits) >= 2 and digits[:2] in IDF_DEPARTMENTS:
            return digits[:2]
    return None


class AsyncRateLimiter:
    """Simple async interval rate limiter to respect upstream API quotas."""

    def __init__(self, min_interval_seconds: float = 0.15) -> None:
        self._min_interval = max(0.0, min_interval_seconds)
        self._last_call = 0.0
        self._lock = asyncio.Lock()

    async def wait(self) -> None:
        """Sleep if needed so consecutive calls honor the configured interval."""
        if self._min_interval <= 0:
            return
        async with self._lock:
            now = time.monotonic()
            elapsed = now - self._last_call
            if elapsed < self._min_interval:
                await asyncio.sleep(self._min_interval - elapsed)
            self._last_call = time.monotonic()
