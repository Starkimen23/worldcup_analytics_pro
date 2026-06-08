"""Model ratings v2 combining official FIFA points with internal historical ratings."""

from __future__ import annotations

import pandas as pd


DEFAULT_FIFA_WEIGHT = 0.90
DEFAULT_HISTORICAL_WEIGHT = 0.07
DEFAULT_RELIABILITY_WEIGHT = 0.03
HISTORICAL_FALLBACK_FACTOR_NO_FIFA = 0.70

MODEL_SCORE_V2_FORMULA = (
    "0.90*fifa_current_strength_score + "
    "0.07*historical_strength_score + "
    "0.03*reliability_score_normalized"
)

if round(DEFAULT_FIFA_WEIGHT + DEFAULT_HISTORICAL_WEIGHT + DEFAULT_RELIABILITY_WEIGHT, 10) != 1.0:
    raise ValueError("Model ratings v2 weights must sum to 1.0.")

MODEL_RATINGS_V2_COLUMNS = [
    "model_team_name",
    "fifa_rank",
    "fifa_team_name",
    "fifa_points",
    "fifa_match_status",
    "ranking_score",
    "adjusted_power_rating",
    "reliability_score",
    "fifa_current_strength_score",
    "historical_strength_score",
    "model_score_v2",
    "model_score_v2_status",
    "model_tier_v2",
    "fifa_weight",
    "historical_weight",
    "reliability_weight",
    "model_score_v2_formula",
    "rating_explanation",
]


def min_max_scale(series: pd.Series, higher_is_better: bool = True) -> pd.Series:
    values = pd.to_numeric(series, errors="coerce")
    non_null = values.dropna()
    if non_null.empty:
        return pd.Series([pd.NA] * len(values), index=values.index, dtype="Float64")

    min_value = non_null.min()
    max_value = non_null.max()
    if min_value == max_value:
        scaled = pd.Series(100.0, index=values.index, dtype="float64")
        scaled[values.isna()] = pd.NA
        return scaled.astype("Float64")

    scaled = (values - min_value) / (max_value - min_value) * 100
    if not higher_is_better:
        scaled = 100 - scaled
    return scaled.astype("Float64")


def build_fifa_current_strength_score(df: pd.DataFrame) -> pd.Series:
    if "fifa_points" not in df.columns:
        return pd.Series([pd.NA] * len(df), index=df.index, dtype="Float64")
    return min_max_scale(df["fifa_points"], higher_is_better=True)


def build_historical_strength_score(df: pd.DataFrame) -> pd.Series:
    if "ranking_score" in df.columns:
        source = df["ranking_score"]
    elif "adjusted_power_rating" in df.columns:
        source = df["adjusted_power_rating"]
    else:
        return pd.Series([pd.NA] * len(df), index=df.index, dtype="Float64")
    return min_max_scale(source, higher_is_better=True)


def build_model_score_v2(df: pd.DataFrame) -> pd.Series:
    fifa_score = pd.to_numeric(df.get("fifa_current_strength_score"), errors="coerce")
    historical_score = pd.to_numeric(df.get("historical_strength_score"), errors="coerce")
    reliability = pd.to_numeric(df.get("reliability_score"), errors="coerce").fillna(0)
    reliability_score = (reliability.clip(lower=0, upper=1) * 100).astype("float64")
    has_fifa = df.get("fifa_match_status", pd.Series(index=df.index, dtype="object")).eq("matched")
    has_fifa = has_fifa & fifa_score.notna()

    combined = (
        fifa_score * DEFAULT_FIFA_WEIGHT
        + historical_score.fillna(0) * DEFAULT_HISTORICAL_WEIGHT
        + reliability_score * DEFAULT_RELIABILITY_WEIGHT
    )
    fallback = historical_score * HISTORICAL_FALLBACK_FACTOR_NO_FIFA
    result = combined.where(has_fifa, fallback)
    return result.round(2).astype("Float64")


def assign_model_tier_v2(score) -> str:
    if score is None or pd.isna(score):
        return "Unrated"
    score = float(score)
    if score >= 85:
        return "Elite"
    if score >= 75:
        return "Contender"
    if score >= 65:
        return "Strong"
    if score >= 55:
        return "Competitive"
    if score >= 45:
        return "Developing"
    return "Long Shot"


def build_team_model_ratings_v2(ratings_with_fifa_df: pd.DataFrame) -> pd.DataFrame:
    ratings = ratings_with_fifa_df.copy(deep=True)
    ratings["fifa_current_strength_score"] = build_fifa_current_strength_score(ratings)
    ratings["historical_strength_score"] = build_historical_strength_score(ratings)
    ratings["model_score_v2"] = build_model_score_v2(ratings)

    has_fifa = ratings.get("fifa_match_status", pd.Series(index=ratings.index)).eq("matched")
    has_fifa = has_fifa & pd.to_numeric(ratings.get("fifa_points"), errors="coerce").notna()
    ratings["model_score_v2_status"] = has_fifa.map(
        {True: "fifa_enhanced", False: "historical_fallback_no_fifa"}
    )
    ratings["model_tier_v2"] = ratings["model_score_v2"].apply(assign_model_tier_v2)
    ratings["fifa_weight"] = DEFAULT_FIFA_WEIGHT
    ratings["historical_weight"] = DEFAULT_HISTORICAL_WEIGHT
    ratings["reliability_weight"] = DEFAULT_RELIABILITY_WEIGHT
    ratings["model_score_v2_formula"] = MODEL_SCORE_V2_FORMULA
    ratings["rating_explanation"] = ratings["model_score_v2_status"].map(
        {
            "fifa_enhanced": (
                "Internal FIFA-heavy model_score_v2 using official FIFA points as the dominant current "
                "signal, with smaller internal historical and reliability adjustments. Not an official FIFA ranking."
            ),
            "historical_fallback_no_fifa": (
                "Internal model_score_v2 fallback using 70% of historical internal strength because no FIFA "
                "match is available. Not FIFA ranking, not FIFA points, and not Elo."
            ),
        }
    )

    ratings = ratings.sort_values(
        ["model_score_v2", "ranking_score", "model_team_name"],
        ascending=[False, False, True],
        na_position="last",
    ).reset_index(drop=True)
    return ratings
