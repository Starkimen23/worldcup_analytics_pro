"""Prediction request and response schemas."""

from typing import Any

from pydantic import BaseModel


class MatchPredictionRequest(BaseModel):
    team_a: str
    team_b: str
    model_version: str = "v4_1_weighted_softmax_elo_form"


class MatchPredictionResponse(BaseModel):
    team_a: str
    team_b: str
    expected_goals_team_a: float
    expected_goals_team_b: float
    total_expected_goals: float
    prob_team_a_win: float
    prob_draw: float
    prob_team_b_win: float
    most_likely_score: str | None
    top_scorelines: list[dict[str, Any]]
    model_name: str
    model_version: str
    rating_column_used: str
    disclaimer: str
