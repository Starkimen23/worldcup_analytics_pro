"""Manual team form/context adjustments for product analytics."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from src.config import DEFAULT_ENCODING
from src.paths import TEAM_FORM_EXTERNAL_DIR

TEAM_FORM_DATA_DIR = TEAM_FORM_EXTERNAL_DIR
TEAM_FORM_MANUAL_PATH = TEAM_FORM_DATA_DIR / "team_form_manual.csv"


def load_team_form_data(path: Path | None = None) -> pd.DataFrame:
    """Load optional manual team form context data."""
    resolved_path = path or TEAM_FORM_MANUAL_PATH
    if not resolved_path.exists():
        return pd.DataFrame(
            columns=[
                "team_name",
                "form_index",
                "squad_strength",
                "injury_risk",
                "manager_stability",
                "notes",
            ]
        )
    return pd.read_csv(resolved_path, encoding=DEFAULT_ENCODING)


def apply_manual_team_adjustments(
    base_probabilities: dict,
    home_team_adjustment: float = 0,
    away_team_adjustment: float = 0,
) -> dict:
    """Apply conservative manual probability adjustments and normalize to 1."""
    home_key = "prob_team_a_win"
    draw_key = "prob_draw"
    away_key = "prob_team_b_win"
    home_base = _probability(base_probabilities.get(home_key))
    draw_base = _probability(base_probabilities.get(draw_key))
    away_base = _probability(base_probabilities.get(away_key))

    home_factor = 1 + (_adjustment_to_fraction(home_team_adjustment) * 0.60)
    away_factor = 1 + (_adjustment_to_fraction(away_team_adjustment) * 0.60)
    adjusted_home = max(0.0, home_base * home_factor)
    adjusted_away = max(0.0, away_base * away_factor)
    adjusted_draw = max(0.0, draw_base)
    total = adjusted_home + adjusted_draw + adjusted_away
    if total <= 0:
        adjusted_home, adjusted_draw, adjusted_away = home_base, draw_base, away_base
        total = adjusted_home + adjusted_draw + adjusted_away or 1.0

    result = {
        "prob_team_a_win": round(adjusted_home / total, 4),
        "prob_draw": round(adjusted_draw / total, 4),
        "prob_team_b_win": round(adjusted_away / total, 4),
        "home_team_adjustment": home_team_adjustment,
        "away_team_adjustment": away_team_adjustment,
    }
    result["delta_prob_team_a_win"] = round(result["prob_team_a_win"] - home_base, 4)
    result["delta_prob_draw"] = round(result["prob_draw"] - draw_base, 4)
    result["delta_prob_team_b_win"] = round(result["prob_team_b_win"] - away_base, 4)
    result["disclaimer"] = (
        "Manual adjustments are exploratory scenario controls, not model training, "
        "financial advice, or betting recommendations."
    )
    return result


def compute_adjusted_match_context(
    home_team: str,
    away_team: str,
    ratings_df: pd.DataFrame,
    form_df: pd.DataFrame | None = None,
) -> dict:
    """Return manual form and rating context for a matchup."""
    form = form_df.copy() if form_df is not None else load_team_form_data()
    home_form = _row_for_team(form, home_team, "team_name")
    away_form = _row_for_team(form, away_team, "team_name")
    home_rating = _row_for_team(ratings_df, home_team, "model_team_name")
    away_rating = _row_for_team(ratings_df, away_team, "model_team_name")

    return {
        "home_team": home_team,
        "away_team": away_team,
        "home_form_index": _value(home_form, "form_index"),
        "away_form_index": _value(away_form, "form_index"),
        "home_squad_strength": _value(home_form, "squad_strength"),
        "away_squad_strength": _value(away_form, "squad_strength"),
        "home_injury_risk": _value(home_form, "injury_risk"),
        "away_injury_risk": _value(away_form, "injury_risk"),
        "home_model_score_v2": _value(home_rating, "model_score_v2"),
        "away_model_score_v2": _value(away_rating, "model_score_v2"),
        "notes": {
            home_team: _value(home_form, "notes"),
            away_team: _value(away_form, "notes"),
        },
    }


def _adjustment_to_fraction(value: float) -> float:
    numeric = float(value or 0)
    if abs(numeric) > 1:
        return numeric / 100
    return numeric


def _probability(value: Any) -> float:
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return 0.0
    return min(1.0, max(0.0, numeric))


def _row_for_team(df: pd.DataFrame, team_name: str, column: str) -> pd.Series:
    if df.empty or column not in df.columns:
        return pd.Series(dtype="object")
    keys = df[column].astype(str).str.casefold()
    rows = df[keys == str(team_name).casefold()]
    if rows.empty:
        return pd.Series(dtype="object")
    return rows.iloc[0]


def _value(row: pd.Series, column: str) -> Any:
    if row.empty or column not in row.index or pd.isna(row[column]):
        return None
    return row[column]
