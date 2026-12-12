from __future__ import annotations

import httpx
import pytest
from redis.exceptions import ConnectionError as RedisConnectionError

from agents.tools.prim_client import PrimClient
from backend.app.core.cache import RedisCache, build_cache_key, hash_params
from backend.app.db.models import Base


class InMemoryRedis:
    """Minimal in-memory Redis mock supporting get/setex/delete/ping."""

    def __init__(self, *, fail: bool = False) -> None:
        self.store: dict[str, str] = {}
        self.fail = fail

    def get(self, key: str) -> str | None:
        if self.fail:
            raise RedisConnectionError("Redis unreachable")
        return self.store.get(key)

    def setex(self, key: str, ttl: int, value: str) -> bool:
        if self.fail:
            raise RedisConnectionError("Redis unreachable")
        self.store[key] = value
        return True

    def delete(self, *keys: str) -> int:
        if self.fail:
            raise RedisConnectionError("Redis unreachable")
        removed = 0
        for k in keys:
            if k in self.store:
                del self.store[k]
                removed += 1
        return removed

    def ping(self) -> bool:
        if self.fail:
            raise RedisConnectionError("Redis unreachable")
        return True


def test_cache_key_determinism_and_stale_fallback() -> None:
    k1 = build_cache_key("poi", "query", hash_params({"b": 2, "a": 1}))
    k2 = build_cache_key("poi", "query", hash_params({"a": 1, "b": 2}))
    assert k1 == k2

    mem = InMemoryRedis()
    cache = RedisCache(client=mem)
    assert cache.ping() is True
    assert cache.set_with_stale(k1, {"count": 3}, ttl_seconds=60, stale_ttl_seconds=600) is True

    fresh = cache.get_with_stale(k1)
    assert fresh is not None
    assert fresh.is_stale is False
    assert fresh.value == {"count": 3}

    # Simulate fresh TTL expiration while stale copy survives
    del mem.store[k1]
    stale = cache.get_with_stale(k1)
    assert stale is not None
    assert stale.is_stale is True
    assert stale.value == {"count": 3}


def test_cache_fails_open_when_redis_unavailable() -> None:
    cache = RedisCache(client=InMemoryRedis(fail=True))
    assert cache.ping() is False
    assert cache.get_json("any") is None
    assert cache.set_json("any", {"x": 1}, ttl_seconds=30) is False
    assert cache.get_with_stale("any") is None


@pytest.mark.anyio
async def test_prim_client_caches_live_response_and_serves_stale_on_error() -> None:
    mem = InMemoryRedis()
    cache = RedisCache(client=mem)
    calls = {"count": 0}

    def ok_handler(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        assert request.headers.get("apikey") == "prim-test-key"
        return httpx.Response(
            200,
            json={
                "journeys": [
                    {
                        "duration": 900,
                        "nb_transfers": 1,
                        "sections": [
                            {
                                "type": "street_network",
                                "duration": 180,
                                "from": {"name": "Louvre"},
                                "to": {"name": "Palais Royal"},
                            },
                            {
                                "type": "public_transport",
                                "duration": 720,
                                "display_informations": {"commercial_mode": "Metro", "code": "1"},
                                "from": {"name": "Palais Royal"},
                                "to": {"name": "Bastille"},
                            },
                        ],
                    }
                ]
            },
        )

    client = PrimClient(
        api_key="prim-test-key",
        cache=cache,
        transport=httpx.MockTransport(ok_handler),
    )
    res1 = await client.search_journey(
        origin_lat=48.8606, origin_lon=2.3376, dest_lat=48.8530, dest_lon=2.3690
    )
    assert res1.source == "prim"
    assert res1.duration_minutes == 15
    assert res1.is_fallback is False
    assert calls["count"] == 1

    # Second call hits Redis fresh cache without HTTP call
    res2 = await client.search_journey(
        origin_lat=48.8606, origin_lon=2.3376, dest_lat=48.8530, dest_lon=2.3690
    )
    assert res2.duration_minutes == 15
    assert calls["count"] == 1

    # Expire fresh key and force upstream 503 -> must fall back to stale cache with flag
    for key in list(mem.store.keys()):
        if not key.endswith(":stale"):
            del mem.store[key]

    def fail_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    failing_client = PrimClient(
        api_key="prim-test-key",
        cache=cache,
        transport=httpx.MockTransport(fail_handler),
    )
    res3 = await failing_client.search_journey(
        origin_lat=48.8606, origin_lon=2.3376, dest_lat=48.8530, dest_lon=2.3690
    )
    assert res3.is_stale is True
    assert res3.is_fallback is True
    assert res3.uncertainty_reason is not None


@pytest.mark.anyio
async def test_prim_client_haversine_fallback_without_api_key() -> None:
    client = PrimClient(api_key="", cache=None)
    res = await client.search_journey(
        origin_lat=48.8606, origin_lon=2.3376, dest_lat=48.8049, dest_lon=2.1204
    )
    assert res.source == "haversine_fallback"
    assert res.is_fallback is True
    assert res.duration_minutes > 10
    assert res.uncertainty_reason is not None


def test_sqlalchemy_metadata_registers_poi_and_gtfs_tables() -> None:
    expected = {
        "pois",
        "gtfs_stops",
        "gtfs_routes",
        "gtfs_trips",
        "gtfs_stop_times",
        "gtfs_calendar",
        "gtfs_calendar_dates",
    }
    assert expected.issubset(set(Base.metadata.tables.keys()))
