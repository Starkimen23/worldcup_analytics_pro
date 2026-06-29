"""Versioned contract shared by match prediction and tournament adapters."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from src.prediction_modes import MATCH_DISTRIBUTION_VERSION


@dataclass(slots=True)
class MatchDistribution:
    home_team: str
    away_team: str
    as_of: str
    model_version: str
    prediction_mode: str
    p_home_win: float
    p_draw: float
    p_away_win: float
    expected_goals_home: float | None
    expected_goals_away: float | None
    scoreline_matrix: list[dict[str, Any]] = field(default_factory=list)
    scoreline_source: str = "unavailable"
    knockout_advance_probs: dict[str, Any] | None = None
    features: dict[str, Any] = field(default_factory=dict)
    sources: dict[str, Any] = field(default_factory=dict)
    warnings: list[dict[str, Any]] = field(default_factory=list)
    data_quality: dict[str, Any] = field(default_factory=dict)
    raw_model_probs: dict[str, float] = field(default_factory=dict)
    postprocessed_probs: dict[str, float] = field(default_factory=dict)
    calibrator_version: str | None = None
    overlay_applied: bool = False
    contract_version: str = MATCH_DISTRIBUTION_VERSION

    def __post_init__(self) -> None:
        total = self.p_home_win + self.p_draw + self.p_away_win
        if abs(total - 1.0) > 0.01:
            raise ValueError(f"MatchDistribution probabilities must sum to 1, got {total:.6f}.")

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload.update(
            {
                "team_a": self.home_team,
                "team_b": self.away_team,
                "prob_team_a_win": self.p_home_win,
                "prob_draw": self.p_draw,
                "prob_team_b_win": self.p_away_win,
                "expected_goals_team_a": self.expected_goals_home,
                "expected_goals_team_b": self.expected_goals_away,
                "poisson_lambdas": {
                    "home": self.expected_goals_home,
                    "away": self.expected_goals_away,
                },
                "goal_lambdas": {
                    "home": self.expected_goals_home,
                    "away": self.expected_goals_away,
                },
                "score_matrix": self.scoreline_matrix,
                "scoreline_matrix_source": self.scoreline_source,
                "data_cutoff": self.sources.get("data_cutoff"),
                "feature_store_cutoff": self.sources.get("feature_store_cutoff"),
                "live_overlay_source_cutoff": self.sources.get("live_overlay_source_cutoff"),
                "live_overlay_enabled": self.sources.get("live_overlay_enabled"),
                "features_used": self.features,
            }
        )
        return payload
