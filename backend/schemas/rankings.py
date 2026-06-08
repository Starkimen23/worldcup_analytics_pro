"""Ranking response schemas."""

from pydantic import BaseModel


class RankingItem(BaseModel):
    model_team_name: str
    matches_played: int
    sample_size_label: str
    is_model_eligible: bool
    power_rating: float | None
    reliability_score: float | None
    adjusted_power_rating: float | None
    ranking_score: float | None
    rating_tier: str | None


class RankingResponse(BaseModel):
    rankings: list[RankingItem]
    count: int
    disclaimer: str
