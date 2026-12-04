"""Prediction routes."""

from fastapi import APIRouter, HTTPException

from backend.schemas.predictions import MatchPredictionRequest
from backend.services.simulation_service import predict_match
from src.lite_model import load_lite_model_payload, predict_match_lite

router = APIRouter(tags=["predictions"])


@router.get("/predict/lite-status")
def predict_lite_status() -> dict:
    """Report ultra-compact WC2026 lite model readiness without loading heavy artifacts."""
    payload = load_lite_model_payload()
    if payload is None:
        return {"status": "unavailable", "model_ready": False, "teams": 0}
    return {
        "status": "ok",
        "model_ready": True,
        "schema_version": payload.get("schema_version"),
        "model_version": payload.get("model_version"),
        "teams": len(payload.get("teams", {})),
        "feature_store_cutoff": payload.get("feature_store_cutoff"),
    }


@router.post("/predict/match-lite")
def predict_match_lite_route(request: MatchPredictionRequest) -> dict:
    """Sub-millisecond 1X2 Softmax v4.1 + Poisson prediction from compact JSON snapshot."""
    try:
        return predict_match_lite(request.team_a, request.team_b)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except FileNotFoundError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


@router.post("/predict/match")
def predict_match_route(request: MatchPredictionRequest) -> dict:
    """Predict one match using Draft Analytica v4.1/P2F with P3H scorelines."""
    try:
        return predict_match(
            request.team_a,
            request.team_b,
            model_version=request.model_version,
            prediction_mode=request.prediction_mode.value,
            as_of=request.forecast_date,
            live_overlay_enabled=request.live_overlay_enabled,
        )
    except ValueError as error:
        status_code = 404 if "Team not found" in str(error) else 400
        raise HTTPException(status_code=status_code, detail=str(error)) from error
