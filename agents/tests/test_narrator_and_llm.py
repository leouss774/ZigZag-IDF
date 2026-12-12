from __future__ import annotations

import httpx
import pytest

from agents.llm.client import LLMClient
from agents.nodes.narrator import run_narrator
from agents.nodes.replanner import explain_replan
from backend.app.core.cache import RedisCache
from backend.tests.test_cache_and_prim import InMemoryRedis


@pytest.mark.anyio
async def test_llm_client_caches_and_falls_back_cleanly() -> None:
    calls = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        assert request.headers.get("authorization") == "Bearer groq-test-key"
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "10h-12h : Musée du Louvre."}}]},
        )

    cache = RedisCache(client=InMemoryRedis())
    client = LLMClient(
        api_key="groq-test-key",
        cache=cache,
        transport=httpx.MockTransport(handler),
    )
    r1 = await client.complete(system_prompt="sys", user_prompt="usr")
    assert r1.is_fallback is False
    assert "Louvre" in r1.content
    assert calls["count"] == 1

    # Second identical call hits Redis cache
    r2 = await client.complete(system_prompt="sys", user_prompt="usr")
    assert r2.content == r1.content
    assert calls["count"] == 1

    # Missing key -> fallback flag
    no_key = LLMClient(api_key="", cache=None)
    r3 = await no_key.complete(system_prompt="sys", user_prompt="usr")
    assert r3.is_fallback is True


@pytest.mark.anyio
async def test_narrator_and_replanner_fallback_and_live_mock() -> None:
    state = {
        "trip_config": {"date": "2026-12-14", "language": "fr"},
        "context": {"weather": {"summary": "Averses faibles", "is_rainy": True}},
        "plan_steps": [
            {
                "poi_id": "seed:louvre",
                "name": "Musée du Louvre",
                "category": "museum",
                "start_time": "09:00",
                "end_time": "11:00",
                "travel_minutes": 10,
                "locked": True,
            }
        ],
        "replan_reason": "Pluie détectée : bascule vers des activités intérieures (Plan B)",
    }

    # Deterministic fallback when no LLM key
    out_fb = await run_narrator(state, llm_client=LLMClient(api_key=""))
    assert "Musée du Louvre" in out_fb["narrative"]
    assert "09:00–11:00" in out_fb["narrative"]

    # Mocked Groq response
    groq_mock = LLMClient(
        api_key="groq-key",
        transport=httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                json={"choices": [{"message": {"content": "Matinée au Louvre sous la pluie."}}]},
            )
        ),
    )
    out_llm = await run_narrator(state, llm_client=groq_mock)
    assert out_llm["narrative"] == "Matinée au Louvre sous la pluie."

    exp = await explain_replan(state, llm_client=LLMClient(api_key=""))
    assert "Pluie détectée" in exp
