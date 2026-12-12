"""Groq / OpenAI-compatible async LLM client with Redis caching and fallback."""

from __future__ import annotations

import logging
from typing import Any

import httpx
from pydantic import BaseModel

from backend.app.config import settings
from backend.app.core.cache import RedisCache, build_cache_key, hash_params

logger = logging.getLogger(__name__)

DEFAULT_GROQ_BASE_URL = "https://api.groq.com/openai/v1"
DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"


class LLMResponse(BaseModel):
    """Structured wrapper around an LLM completion."""

    content: str
    model: str
    is_fallback: bool = False
    error: str | None = None


class LLMClient:
    """Async OpenAI-compatible client (Groq default) with Redis cache and timeout."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str = DEFAULT_GROQ_BASE_URL,
        model: str = DEFAULT_GROQ_MODEL,
        cache: RedisCache | None = None,
        timeout_seconds: float = 15.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.api_key = api_key if api_key is not None else settings.llm_api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.cache = cache
        self.timeout_seconds = timeout_seconds
        self._transport = transport

    async def complete(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.3,
        max_tokens: int = 700,
    ) -> LLMResponse:
        """Generate a completion, returning `is_fallback=True` if key is missing or API fails."""
        if not self.api_key:
            return LLMResponse(
                content="",
                model=self.model,
                is_fallback=True,
                error="LLM_API_KEY not configured",
            )

        cache_key = build_cache_key(
            "llm",
            "chat",
            hash_params(
                {
                    "model": self.model,
                    "sys": system_prompt,
                    "usr": user_prompt,
                    "temp": temperature,
                }
            ),
        )
        if self.cache is not None:
            cached = self.cache.get_json(cache_key)
            if isinstance(cached, dict) and cached.get("content"):
                return LLMResponse(content=str(cached["content"]), model=self.model)

        payload: dict[str, Any] = {
            "model": self.model,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds, transport=self._transport
            ) as client:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    json=payload,
                    headers=headers,
                )
                response.raise_for_status()
                data = response.json()
                choices = data.get("choices") or []
                content = ""
                if choices and isinstance(choices[0], dict):
                    msg = choices[0].get("message") or {}
                    content = str(msg.get("content") or "").strip()
                if not content:
                    return LLMResponse(
                        content="",
                        model=self.model,
                        is_fallback=True,
                        error="Empty LLM response",
                    )
                if self.cache is not None:
                    self.cache.set_json(cache_key, {"content": content}, ttl_seconds=3600)
                return LLMResponse(content=content, model=self.model, is_fallback=False)
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("LLM completion failed: %s", exc)
            return LLMResponse(
                content="",
                model=self.model,
                is_fallback=True,
                error=f"LLM error ({type(exc).__name__})",
            )
