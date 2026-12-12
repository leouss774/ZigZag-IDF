"""Fail-open Redis cache wrapper with fresh and stale fallback support."""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import redis
from redis.exceptions import RedisError

from backend.app.config import settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CacheLookup:
    """Result of a cache lookup that supports stale fallback entries."""

    value: Any
    cached_at: str | None = None
    is_stale: bool = False


def hash_params(params: dict[str, Any]) -> str:
    """Return a short deterministic SHA-256 hex digest for cache key parameters."""
    canonical = json.dumps(params, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def build_cache_key(namespace: str, *parts: str) -> str:
    """Build a namespaced Redis cache key."""
    cleaned = [part.strip(":") for part in parts if part]
    return ":".join(["zigzag", namespace, *cleaned])


class RedisCache:
    """Fail-open JSON Redis cache with optional stale-entry fallback."""

    def __init__(
        self,
        redis_url: str | None = None,
        client: Any | None = None,
        socket_timeout: float = 1.5,
    ) -> None:
        self._redis_url = redis_url or settings.redis_url
        self._client = client
        self._socket_timeout = socket_timeout

    @property
    def client(self) -> Any:
        """Lazily initialize the Redis client."""
        if self._client is None:
            self._client = redis.Redis.from_url(
                self._redis_url,
                decode_responses=True,
                socket_connect_timeout=self._socket_timeout,
                socket_timeout=self._socket_timeout,
            )
        return self._client

    def get_json(self, key: str) -> Any | None:
        """Fetch and decode a JSON value from Redis; returns None on miss or error."""
        try:
            raw = self.client.get(key)
        except (RedisError, OSError) as exc:
            logger.warning("Redis GET failed for key %s: %s", key, exc)
            return None
        if raw is None:
            return None
        try:
            return json.loads(raw)
        except (TypeError, json.JSONDecodeError) as exc:
            logger.warning("Corrupt JSON in Redis key %s: %s", key, exc)
            return None

    def set_json(self, key: str, value: Any, ttl_seconds: int) -> bool:
        """Serialize and store a JSON value with TTL; fails open on Redis errors."""
        if ttl_seconds <= 0:
            return False
        try:
            payload = json.dumps(value, default=str, ensure_ascii=False)
            self.client.setex(key, ttl_seconds, payload)
            return True
        except (RedisError, OSError, TypeError) as exc:
            logger.warning("Redis SETEX failed for key %s: %s", key, exc)
            return False

    def get_with_stale(self, key: str) -> CacheLookup | None:
        """Fetch fresh cache entry or fall back to its stale backup entry."""
        fresh = self.get_json(key)
        if fresh is not None:
            if isinstance(fresh, dict) and "__payload__" in fresh:
                return CacheLookup(
                    value=fresh["__payload__"],
                    cached_at=fresh.get("__cached_at__"),
                    is_stale=False,
                )
            return CacheLookup(value=fresh, is_stale=False)

        stale = self.get_json(f"{key}:stale")
        if stale is not None:
            if isinstance(stale, dict) and "__payload__" in stale:
                return CacheLookup(
                    value=stale["__payload__"],
                    cached_at=stale.get("__cached_at__"),
                    is_stale=True,
                )
            return CacheLookup(value=stale, is_stale=True)
        return None

    def set_with_stale(
        self,
        key: str,
        value: Any,
        ttl_seconds: int,
        stale_ttl_seconds: int | None = None,
    ) -> bool:
        """Store both a fresh entry and a longer-lived stale fallback copy."""
        envelope = {
            "__cached_at__": datetime.now(UTC).isoformat(),
            "__payload__": value,
        }
        ok = self.set_json(key, envelope, ttl_seconds)
        stale_ttl = stale_ttl_seconds or settings.cache_stale_ttl_seconds
        if stale_ttl > ttl_seconds:
            self.set_json(f"{key}:stale", envelope, stale_ttl)
        return ok

    def delete(self, key: str) -> None:
        """Delete a key and its stale shadow if present."""
        try:
            self.client.delete(key, f"{key}:stale")
        except (RedisError, OSError) as exc:
            logger.warning("Redis DELETE failed for key %s: %s", key, exc)

    def ping(self) -> bool:
        """Check whether Redis is reachable."""
        try:
            return bool(self.client.ping())
        except (RedisError, OSError):
            return False


_default_cache: RedisCache | None = None


def get_cache() -> RedisCache:
    """Return the shared RedisCache instance."""
    global _default_cache
    if _default_cache is None:
        _default_cache = RedisCache()
    return _default_cache
