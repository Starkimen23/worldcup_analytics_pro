"""Health-check routes."""

from datetime import datetime, timezone
import os

from fastapi import APIRouter

from src.config import APP_VERSION, PROJECT_NAME

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict:
    """Return backend health and engine availability."""
    return {
        "status": "ok",
        "project": PROJECT_NAME,
        "version": APP_VERSION,
        "engine": "available",
        "environment": os.getenv("APP_ENV", "development"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
