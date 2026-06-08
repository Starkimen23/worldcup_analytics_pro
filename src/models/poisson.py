"""Baseline Poisson goal model for single-match predictions."""

from __future__ import annotations

import math
from typing import Any

import pandas as pd

from src.entities import normalize_team_name

FORBIDDEN_EXTERNAL_RATING_COLUMNS = {"fifa_points", "fifa_rank", "elo_rating"}


class PoissonGoalModel:
    """Simple, explainable Poisson model based on internal model ratings."""

    model_name = "PoissonGoalModel"

    def __init__(
        self,
        max_goals: int = 10,
        home_advantage: float = 0.0,
        baseline_goals: float = 1.20,
        attack_weight: float = 0.60,
        defense_weight: float = 0.40,
        rating_weight: float = 0.20,
        min_expected_goals: float = 0.25,
        max_expected_goals: float = 3.25,
        min_rating_adjustment: float = 0.75,
        max_rating_adjustment: float = 1.25,
        rating_column: str | None = None,
        fallback_rating_columns: list[str] | None = None,
        model_version: str = "baseline_v1",
    ) -> None:
        self.max_goals = max_goals
        self.home_advantage = home_advantage
        self.baseline_goals = baseline_goals
        self.attack_weight = attack_weight
        self.defense_weight = defense_weight
        self.rating_weight = rating_weight
        self.min_expected_goals = min_expected_goals
        self.max_expected_goals = max_expected_goals
        self.min_rating_adjustment = min_rating_adjustment
        self.max_rating_adjustment = max_rating_adjustment
        self.rating_column = rating_column
        self.fallback_rating_columns = fallback_rating_columns or []
        self.model_version = model_version
        self.model_version_warning: str | None = None
        self.team_table = pd.DataFrame()
        self.global_avg_goals_for = baseline_goals
        self._team_lookup: dict[str, int] = {}
        self._expected_goals_cache: dict[tuple[str, str], dict[str, Any]] = {}
        self._score_matrix_cache: dict[tuple[str, str], pd.DataFrame] = {}
        self._is_fitted = False

    def fit(
        self,
        team_features_df: pd.DataFrame,
        team_ratings_df: pd.DataFrame | None = None,
    ) -> "PoissonGoalModel":
        """Fit the model from model-ready ratings or compatible feature tables."""
        table = team_features_df.copy()
        if team_ratings_df is not None and not team_ratings_df.empty:
            table = self._merge_optional_ratings(table, team_ratings_df)

        table = self._prepare_team_table(table)
        self.team_table = table
        self._team_lookup = {
            str(team_name).casefold(): index
            for index, team_name in table["model_team_name"].items()
            if pd.notna(team_name)
        }
        self._expected_goals_cache.clear()
        self._score_matrix_cache.clear()

        valid_goal_rates = pd.to_numeric(
            table["avg_goals_for"],
            errors="coerce",
        )
        valid_goal_rates = valid_goal_rates[valid_goal_rates > 0]
        if not valid_goal_rates.empty:
            self.global_avg_goals_for = float(valid_goal_rates.mean())

        self._is_fitted = True
        return self

    def predict_expected_goals(self, team_a: str, team_b: str) -> dict:
        """Predict expected goals for two teams."""
        cache_key = self._prediction_cache_key(team_a, team_b)
        if cache_key in self._expected_goals_cache:
            return self._expected_goals_cache[cache_key].copy()

        strength_a = self.get_team_strength(team_a)
        strength_b = self.get_team_strength(team_b)

        global_average = self.global_avg_goals_for or self.baseline_goals
        attack_factor_a = self._safe_factor(strength_a["avg_goals_for"], global_average)
        attack_factor_b = self._safe_factor(strength_b["avg_goals_for"], global_average)
        defense_factor_a = self._safe_factor(
            strength_a["avg_goals_against"],
            global_average,
        )
        defense_factor_b = self._safe_factor(
            strength_b["avg_goals_against"],
            global_average,
        )

        rating_difference = strength_a["rating_value"] - strength_b["rating_value"]
        rating_adjustment_a = self._rating_adjustment(rating_difference)
        rating_adjustment_b = self._rating_adjustment(-rating_difference)

        # Exponents dampen strong attack/defense factors so elite matchups do
        # not explode into unrealistic total expected goals.
        expected_goals_a = (
            self.baseline_goals
            * (attack_factor_a**self.attack_weight)
            * (defense_factor_b**self.defense_weight)
            * rating_adjustment_a
            * (1 + self.home_advantage)
        )
        expected_goals_b = (
            self.baseline_goals
            * (attack_factor_b**self.attack_weight)
            * (defense_factor_a**self.defense_weight)
            * rating_adjustment_b
        )

        result = {
            "team_a": strength_a["model_team_name"],
            "team_b": strength_b["model_team_name"],
            "expected_goals_team_a": round(
                self._clamp(
                    expected_goals_a,
                    self.min_expected_goals,
                    self.max_expected_goals,
                ),
                4,
            ),
            "expected_goals_team_b": round(
                self._clamp(
                    expected_goals_b,
                    self.min_expected_goals,
                    self.max_expected_goals,
                ),
                4,
            ),
            "rating_adjustment_team_a": round(rating_adjustment_a, 4),
            "rating_adjustment_team_b": round(rating_adjustment_b, 4),
            "rating_column_used_team_a": strength_a["rating_used"],
            "rating_column_used_team_b": strength_b["rating_used"],
            "rating_value_team_a": round(strength_a["rating_value"], 4),
            "rating_value_team_b": round(strength_b["rating_value"], 4),
            "rating_column_used": self._combined_rating_column_label(
                strength_a["rating_used"],
                strength_b["rating_used"],
            ),
        }
        self._expected_goals_cache[cache_key] = result.copy()
        return result

    def predict_score_matrix(self, team_a: str, team_b: str) -> pd.DataFrame:
        """Return scoreline probabilities from 0-0 through max_goals-max_goals."""
        cache_key = self._prediction_cache_key(team_a, team_b)
        if cache_key in self._score_matrix_cache:
            return self._score_matrix_cache[cache_key].copy()

        expected = self.predict_expected_goals(team_a, team_b)
        lambda_a = expected["expected_goals_team_a"]
        lambda_b = expected["expected_goals_team_b"]

        records: list[dict[str, Any]] = []
        for team_a_goals in range(self.max_goals + 1):
            probability_a = self._poisson_pmf(team_a_goals, lambda_a)
            for team_b_goals in range(self.max_goals + 1):
                probability_b = self._poisson_pmf(team_b_goals, lambda_b)
                records.append(
                    {
                        "team_a_goals": team_a_goals,
                        "team_b_goals": team_b_goals,
                        "probability": probability_a * probability_b,
                    }
                )

        matrix = pd.DataFrame(records)
        self._score_matrix_cache[cache_key] = matrix.copy()
        return matrix

    def predict_match_probabilities(self, team_a: str, team_b: str) -> dict:
        """Predict 1X2 probabilities and likely scorelines."""
        strength_a = self.get_team_strength(team_a)
        strength_b = self.get_team_strength(team_b)
        expected = self.predict_expected_goals(team_a, team_b)
        matrix = self.predict_score_matrix(team_a, team_b)
        total_probability = matrix["probability"].sum()

        if total_probability == 0:
            total_probability = 1.0

        team_a_win = matrix["team_a_goals"] > matrix["team_b_goals"]
        draw = matrix["team_a_goals"] == matrix["team_b_goals"]
        team_b_win = matrix["team_a_goals"] < matrix["team_b_goals"]

        prob_team_a_win = matrix.loc[team_a_win, "probability"].sum() / total_probability
        prob_draw = matrix.loc[draw, "probability"].sum() / total_probability
        prob_team_b_win = matrix.loc[team_b_win, "probability"].sum() / total_probability

        top_scorelines_df = matrix.sort_values(
            "probability",
            ascending=False,
        ).head(5)
        top_scorelines = [
            {
                "scoreline": f"{int(row.team_a_goals)}-{int(row.team_b_goals)}",
                "team_a_goals": int(row.team_a_goals),
                "team_b_goals": int(row.team_b_goals),
                "probability": round(float(row.probability), 4),
            }
            for row in top_scorelines_df.itertuples(index=False)
        ]
        most_likely_score = top_scorelines[0]["scoreline"] if top_scorelines else None

        warnings: list[str] = []
        if self.model_version_warning:
            warnings.append(self.model_version_warning)
        if not strength_a["is_model_eligible"] or not strength_b["is_model_eligible"]:
            warnings.append("One or both teams have limited sample size.")

        total_expected_goals = round(
            expected["expected_goals_team_a"] + expected["expected_goals_team_b"],
            4,
        )
        if total_expected_goals > 4.2:
            warnings.append("High total expected goals; review calibration for this matchup.")
        if total_expected_goals < 1.0:
            warnings.append("Low total expected goals; review calibration for this matchup.")

        return {
            "team_a": strength_a["model_team_name"],
            "team_b": strength_b["model_team_name"],
            "expected_goals_team_a": expected["expected_goals_team_a"],
            "expected_goals_team_b": expected["expected_goals_team_b"],
            "total_expected_goals": total_expected_goals,
            "rating_column_used": expected["rating_column_used"],
            "rating_column_used_team_a": expected["rating_column_used_team_a"],
            "rating_column_used_team_b": expected["rating_column_used_team_b"],
            "rating_value_team_a": expected["rating_value_team_a"],
            "rating_value_team_b": expected["rating_value_team_b"],
            "rating_adjustment_team_a": expected["rating_adjustment_team_a"],
            "rating_adjustment_team_b": expected["rating_adjustment_team_b"],
            "prob_team_a_win": round(float(prob_team_a_win), 4),
            "prob_draw": round(float(prob_draw), 4),
            "prob_team_b_win": round(float(prob_team_b_win), 4),
            "most_likely_score": most_likely_score,
            "top_scorelines": top_scorelines,
            "score_matrix": [
                {
                    "scoreline": f"{int(row.team_a_goals)}-{int(row.team_b_goals)}",
                    "team_a_goals": int(row.team_a_goals),
                    "team_b_goals": int(row.team_b_goals),
                    "probability": round(float(row.probability), 4),
                }
                for row in matrix.itertuples(index=False)
            ],
            "warnings": warnings,
            "model_name": self.model_name,
            "model_version": self.model_version,
            "methodology_note": self._methodology_note(),
            "calibration_note": (
                "Attack and defense factors are dampened with exponents, rating "
                "adjustments are clipped, and expected goals are bounded to reduce "
                "inflated scorelines."
            ),
            "model_parameters": self._model_parameters(),
            "disclaimer": self._disclaimer(),
        }

    def predict(self, team_a: str, team_b: str) -> dict:
        """Convenience wrapper for predict_match_probabilities."""
        return self.predict_match_probabilities(team_a, team_b)

    def get_team_strength(self, team_name: str) -> dict:
        """Return model inputs for a team."""
        self._require_fitted()
        normalized_name = normalize_team_name(team_name)
        lookup_key = normalized_name.casefold() if normalized_name else ""

        if lookup_key not in self._team_lookup:
            raise ValueError(f"Team not found in model ratings: {team_name}")

        row = self.team_table.loc[self._team_lookup[lookup_key]]
        rating_used, rating_value = self._resolve_rating_for_row(row)
        return {
            "model_team_name": row["model_team_name"],
            "adjusted_power_rating": float(row["adjusted_power_rating"]),
            "ranking_score": self._nullable_float(row["ranking_score"]),
            "model_score_v2": self._nullable_float(row["model_score_v2"])
            if "model_score_v2" in row.index
            else None,
            "model_score_v3": self._nullable_float(row["model_score_v3"])
            if "model_score_v3" in row.index
            else None,
            "rating_used": rating_used,
            "rating_value": rating_value,
            "avg_goals_for": float(row["avg_goals_for"]),
            "avg_goals_against": float(row["avg_goals_against"]),
            "matches_played": int(row["matches_played"]),
            "is_model_eligible": bool(row["is_model_eligible"]),
            "sample_size_label": row["sample_size_label"],
        }

    def _merge_optional_ratings(
        self,
        features: pd.DataFrame,
        ratings: pd.DataFrame,
    ) -> pd.DataFrame:
        left = features.copy()
        right = ratings.copy()

        if "model_team_name" not in left.columns and "team_name" in left.columns:
            left["model_team_name"] = left["team_name"]
        if "model_team_name" not in right.columns and "team_name" in right.columns:
            right["model_team_name"] = right["team_name"]

        if "model_team_name" not in left.columns or "model_team_name" not in right.columns:
            return left

        merged = left.merge(
            right,
            on="model_team_name",
            how="left",
            suffixes=("", "_rating"),
        )
        for column in right.columns:
            rating_column = f"{column}_rating"
            if column != "model_team_name" and rating_column in merged.columns:
                if column not in merged.columns:
                    merged[column] = merged[rating_column]
                else:
                    merged[column] = merged[column].combine_first(merged[rating_column])
                merged = merged.drop(columns=[rating_column])

        return merged

    def _prepare_team_table(self, table: pd.DataFrame) -> pd.DataFrame:
        prepared = table.copy()
        prepared = prepared.drop(
            columns=[
                column
                for column in FORBIDDEN_EXTERNAL_RATING_COLUMNS
                if column in prepared.columns
            ],
            errors="ignore",
        )

        if "model_team_name" not in prepared.columns and "team_name" in prepared.columns:
            prepared["model_team_name"] = prepared["team_name"]

        if "model_team_name" not in prepared.columns:
            raise ValueError("Model ratings must include model_team_name or team_name.")

        defaults = {
            "avg_goals_for": self.baseline_goals,
            "avg_goals_against": self.baseline_goals,
            "adjusted_power_rating": 50.0,
            "ranking_score": pd.NA,
            "matches_played": 0,
        }
        for column, default in defaults.items():
            if column not in prepared.columns:
                prepared[column] = default

        for column in (
            "avg_goals_for",
            "avg_goals_against",
            "adjusted_power_rating",
            "ranking_score",
            "model_score_v2",
            "model_score_v3",
            "matches_played",
        ):
            if column in prepared.columns:
                prepared[column] = pd.to_numeric(prepared[column], errors="coerce")

        prepared["avg_goals_for"] = prepared["avg_goals_for"].fillna(self.baseline_goals)
        prepared["avg_goals_against"] = prepared["avg_goals_against"].fillna(
            self.baseline_goals
        )
        prepared["adjusted_power_rating"] = prepared["adjusted_power_rating"].fillna(50.0)
        prepared["matches_played"] = prepared["matches_played"].fillna(0).astype(int)

        if "is_model_eligible" not in prepared.columns:
            prepared["is_model_eligible"] = prepared["matches_played"] >= 10
        prepared["is_model_eligible"] = prepared["is_model_eligible"].fillna(False).astype(bool)

        if "sample_size_label" not in prepared.columns:
            prepared["sample_size_label"] = "unknown"

        prepared = prepared[prepared["model_team_name"].notna()].copy()
        prepared["model_team_name"] = prepared["model_team_name"].map(normalize_team_name)
        prepared = prepared[prepared["model_team_name"].notna()].copy()
        return prepared.reset_index(drop=True)

    def _require_fitted(self) -> None:
        if not self._is_fitted:
            raise ValueError("PoissonGoalModel must be fitted before prediction.")

    @staticmethod
    def _poisson_pmf(goals: int, expected_goals: float) -> float:
        return math.exp(-expected_goals) * (expected_goals**goals) / math.factorial(goals)

    @staticmethod
    def _clamp(value: float, minimum: float, maximum: float) -> float:
        return max(minimum, min(maximum, float(value)))

    @staticmethod
    def _safe_factor(value: float, denominator: float) -> float:
        if denominator <= 0:
            return 1.0

        return max(float(value), 0.01) / denominator

    def _rating_adjustment(self, rating_difference: float) -> float:
        adjustment = 1 + ((rating_difference / 100) * self.rating_weight)
        return self._clamp(
            adjustment,
            self.min_rating_adjustment,
            self.max_rating_adjustment,
        )

    def _model_parameters(self) -> dict[str, Any]:
        return {
            "baseline_goals": self.baseline_goals,
            "attack_weight": self.attack_weight,
            "defense_weight": self.defense_weight,
            "rating_weight": self.rating_weight,
            "min_expected_goals": self.min_expected_goals,
            "max_expected_goals": self.max_expected_goals,
            "min_rating_adjustment": self.min_rating_adjustment,
            "max_rating_adjustment": self.max_rating_adjustment,
            "rating_column": self.rating_column,
            "fallback_rating_columns": self.fallback_rating_columns,
            "model_version": self.model_version,
        }

    @staticmethod
    def _nullable_float(value: Any) -> float | None:
        if value is None or pd.isna(value):
            return None

        return float(value)

    def _resolve_rating_for_row(self, row: pd.Series) -> tuple[str, float]:
        candidates: list[str] = []
        if self.rating_column:
            candidates.append(self.rating_column)
        candidates.extend(self.fallback_rating_columns)
        if "adjusted_power_rating" not in candidates:
            candidates.append("adjusted_power_rating")

        for column in candidates:
            if column in row.index and pd.notna(row[column]):
                return column, float(row[column])

        return "neutral_default", 50.0

    def _prediction_cache_key(self, team_a: str, team_b: str) -> tuple[str, str]:
        return (
            (normalize_team_name(team_a) or str(team_a)).casefold(),
            (normalize_team_name(team_b) or str(team_b)).casefold(),
        )

    @staticmethod
    def _combined_rating_column_label(team_a_column: str, team_b_column: str) -> str:
        if team_a_column == team_b_column:
            return team_a_column

        return f"{team_a_column}/{team_b_column}"

    def _methodology_note(self) -> str:
        if self.model_version == "fifa_weighted_v2":
            return (
                "Benchmark Poisson model using model_score_v2 as a reference "
                "rating signal, with reduced dependence on historical goal averages."
            )
        if self.model_version == "ensemble_v3":
            return (
                "Professional ensemble Poisson model using model_score_v3 as the "
                "primary rating signal. model_score_v3 combines reference ranking fields, "
                "historical Elo, model_score_v2 and data-quality components."
            )

        return (
            "Calibrated baseline Poisson model using historical average goals, goals "
            "against, and internal historical model ratings."
        )

    def _disclaimer(self) -> str:
        if self.model_version == "fifa_weighted_v2":
            return (
                "These probabilities are baseline estimates, not certainties. "
                "model_score_v2 uses reference ranking points when available, but the "
                "resulting score is an internal DraftAnalytica WC2026 benchmark, not an "
                "official forecast and not Elo."
            )
        if self.model_version == "ensemble_v3":
            return (
                "These probabilities are ensemble estimates, not certainties. "
                "ensemble_v3 combines reference ranking fields, internally computed Elo, "
                "historical ratings and reliability signals. It is not an official forecast."
            )

        return (
            "These probabilities are baseline estimates, not certainties. "
            "baseline_v1 uses internal historical ratings only; it is not a reference "
            "ranking, reference points, or Elo."
        )
