"""Prediction routes."""

from fastapi import APIRouter, HTTPException

from backend.schemas.predictions import MatchPredictionRequest
from backend.services.simulation_service import predict_match

router = APIRouter(tags=["predictions"])


@router.post("/predict/match")
def predict_match_route(request: MatchPredictionRequest) -> dict:
    """Predict one match using Draft Analytica v4 with Poisson v3.1 scoreline fallback."""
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
