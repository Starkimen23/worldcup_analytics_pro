"""FastAPI application entrypoint."""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.routes import billing, data, email, health, predictions, rankings, reports, simulations, system, world_cup_2026
from backend.auth import routes as auth_routes
from backend.feedback import routes as feedback_routes
from backend.services.v4_prediction_service import _load_v4_lite_state
from src.config import APP_VERSION, PROJECT_NAME
from src.lite_model import load_lite_model_payload


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    # Pre-warm the ~80 KB lite model snapshot on boot (<2 ms) so inference is active immediately.
    try:
        load_lite_model_payload()
        _load_v4_lite_state()
    except Exception:
        pass
    yield


def _cors_allowed_origins() -> list[str]:
    """Return configured CORS origins for portfolio, local, and tunnel domains."""
    configured = os.getenv("CORS_ALLOWED_ORIGINS") or os.getenv("CORS_ORIGINS")
    default = (
        "https://harold.draftanalytica.com,"
        "https://wc2026.draftanalytica.com,"
        "http://localhost:3000,"
        "http://127.0.0.1:3000,"
        "http://localhost:8501,"
        "http://127.0.0.1:8501"
    )
    return [origin.strip() for origin in (configured or default).split(",") if origin.strip()]

app = FastAPI(
    title="Harold Castro Chavez — Data Science & WC2026 Analytics API",
    version=APP_VERSION,
    description=(
        "Public analytics API powering Harold Castro Chavez's Data Science portfolio "
        "and the WC2026 v4.1/P2F match probabilities, P3H scorelines, and Monte Carlo simulations."
    ),
    lifespan=_lifespan,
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
