"""FastAPI application entrypoint."""

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.routes import billing, data, email, health, predictions, rankings, reports, simulations, system, world_cup_2026
from backend.auth import routes as auth_routes
from backend.feedback import routes as feedback_routes
from src.config import APP_VERSION, PROJECT_NAME


def _cors_allowed_origins() -> list[str]:
    """Return configured CORS origins for local, tunnel and beta domains."""
    configured = os.getenv("CORS_ALLOWED_ORIGINS") or os.getenv("CORS_ORIGINS")
    default = (
        "https://wc2026.draftanalytica.com,"
        "http://localhost:3000,"
        "http://127.0.0.1:3000,"
        "http://localhost:8501,"
        "http://127.0.0.1:8501"
    )
    return [origin.strip() for origin in (configured or default).split(",") if origin.strip()]

app = FastAPI(
    title="Copa del Mundo 2026 API",
    version=APP_VERSION,
    description=(
        "API for Draft Analytica v4 match probabilities, auxiliary Poisson v3.1 "
        "scorelines and World Cup 2026 tournament simulations."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_allowed_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(rankings.router)
app.include_router(predictions.router)
app.include_router(simulations.router)
app.include_router(world_cup_2026.router)
app.include_router(data.router)
app.include_router(reports.router)
app.include_router(system.router)
app.include_router(auth_routes.router)
app.include_router(feedback_routes.router)
app.include_router(billing.router)
app.include_router(email.router)
