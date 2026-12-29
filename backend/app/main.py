from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api import cards, mcp, plan, profile, simulation, transport
from backend.app.api.errors import Problem, install_error_handlers
from backend.app.api.security import require_api_key
from backend.app.config import settings

app = FastAPI(title="Assistant touristique Île-de-France", version="1.0.0")
install_error_handlers(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "X-API-Key"],
    expose_headers=["Location"],
)

# The version is in the path: a breaking change gets /v2 and leaves /v1 running.
v1 = APIRouter(
    prefix="/v1",
    dependencies=[Depends(require_api_key)],
    responses={401: {"model": Problem}, 422: {"model": Problem}},
)
for router in (
    plan.router,
    plan.recommendations_router,
    profile.router,
    profile.questionnaire_router,
    cards.router,
    transport.router,
    mcp.router,
    simulation.router,
):
    v1.include_router(router)
app.include_router(v1)


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}
