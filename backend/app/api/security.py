"""API key authentication for every ``/v1`` route."""

import secrets
from typing import Annotated

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

from backend.app.config import settings

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_api_key(key: Annotated[str | None, Security(api_key_header)]) -> None:
    """401 without the right key. No check when ``API_KEY`` is empty (tests, CI)."""
    if not settings.api_key:
        return
    if key is None or not secrets.compare_digest(key.encode(), settings.api_key.encode()):
        raise HTTPException(
            401, "Missing or wrong API key", headers={"WWW-Authenticate": "APIKey"}
        )
