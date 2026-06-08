"""Ranking routes."""

from fastapi import APIRouter, HTTPException, Query

from backend.services.ranking_service import get_model_rankings, has_fifa_ranking_data

router = APIRouter(tags=["rankings"])


@router.get("/rankings/model")
def model_rankings(
    limit: int = Query(default=50, ge=1, le=500),
    eligible_only: bool = True,
) -> dict:
    """Return internal model-ready team rankings."""
    try:
        rankings = get_model_rankings(limit=limit, eligible_only=eligible_only)
    except FileNotFoundError as error:
        raise HTTPException(status_code=500, detail=str(error)) from error

    return {
        "rankings": rankings,
        "count": len(rankings),
        "disclaimer": (
            "model_score_v3 is an internal professional ensemble combining reference fields, "
            "internally computed Elo, model_score_v2 and data-quality signals when available. "
            "model_score_v2 remains a stable benchmark for current form. "
            "Reference rank and points are external fields when available. "
            "Internal scores are not official rankings and are not betting guarantees."
        ),
        "fifa_data_available": has_fifa_ranking_data(),
    }
