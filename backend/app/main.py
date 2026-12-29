from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.cards import router as cards_router
from backend.app.api.mcp import router as mcp_router
from backend.app.api.plan import router as plan_router
from backend.app.api.profile import router as profile_router
from backend.app.api.transport import router as transport_router
from backend.app.config import settings

app = FastAPI(title="Assistant touristique Île-de-France", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)
app.include_router(plan_router)
app.include_router(profile_router)
app.include_router(cards_router)
app.include_router(transport_router)
app.include_router(mcp_router)


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}
