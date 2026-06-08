"""Advanced derived analytics for DraftAnalytica WC2026."""

from __future__ import annotations

import pandas as pd


def compute_dark_horse_score(ratings_df: pd.DataFrame) -> pd.DataFrame:
    """Score teams with strong current ratings but less obvious historical status."""
    if ratings_df.empty:
        return pd.DataFrame(
            columns=[
                "team_name",
                "model_score_v2",
                "ranking_score",
                "reliability",
                "dark_horse_score",
                "dark_horse_label",
            ]
        )

    ratings = ratings_df.copy()
    ratings["team_name"] = _team_name(ratings)
    ratings["model_score_v2"] = _numeric(ratings, "model_score_v2", "ranking_score")
    ratings["ranking_score"] = _numeric(ratings, "ranking_score", "adjusted_power_rating")
    ratings["reliability"] = _numeric(ratings, "reliability_score").fillna(0)
    ratings["model_rank"] = ratings["model_score_v2"].rank(ascending=False, method="min")
    ratings["historical_rank"] = ratings["ranking_score"].rank(ascending=False, method="min")

    historical_gap = (ratings["historical_rank"] - ratings["model_rank"]).clip(lower=0)
    historical_gap_score = (historical_gap / max(len(ratings), 1) * 100).clip(0, 100)
    obvious_penalty = ratings["model_rank"].le(5).astype(float) * 20
    ratings["dark_horse_score"] = (
        (ratings["model_score_v2"].fillna(0) * 0.55)
        + (historical_gap_score * 0.30)
        + (ratings["reliability"].clip(0, 1) * 100 * 0.15)
        - obvious_penalty
    ).clip(0, 100).round(2)
    ratings["dark_horse_label"] = ratings["dark_horse_score"].map(_dark_horse_label)

    columns = [
        "team_name",
        "model_score_v2",
        "ranking_score",
        "reliability",
        "dark_horse_score",
        "dark_horse_label",
    ]
    return ratings.sort_values(
        ["dark_horse_score", "model_score_v2", "team_name"],
        ascending=[False, False, True],
    ).reset_index(drop=True)[columns]


def compute_favorite_risk_score(ratings_df: pd.DataFrame) -> pd.DataFrame:
    """Score highly rated teams that carry model/data risk signals."""
    if ratings_df.empty:
        return pd.DataFrame(
            columns=[
                "team_name",
                "model_score_v2",
                "favorite_risk_score",
                "favorite_risk_label",
            ]
        )

    ratings = ratings_df.copy()
    ratings["team_name"] = _team_name(ratings)
    ratings["model_score_v2"] = _numeric(ratings, "model_score_v2", "ranking_score")
    reliability = _numeric(ratings, "reliability_score").fillna(0).clip(0, 1)
    sample_label = ratings.get("sample_size_label", pd.Series("", index=ratings.index)).fillna("")
    status = ratings.get("model_score_v2_status", pd.Series("", index=ratings.index)).fillna("")

    is_favorite = ratings["model_score_v2"].fillna(0) >= 70
    sample_risk = sample_label.isin(["low_sample", "very_low_sample", "no_sample"]).astype(float) * 25
    fallback_risk = status.astype(str).str.contains("fallback", case=False, na=False).astype(float) * 25
    reliability_risk = (1 - reliability) * 50
    ratings["favorite_risk_score"] = (
        (reliability_risk + sample_risk + fallback_risk).where(is_favorite, 0)
    ).clip(0, 100).round(2)
    ratings["favorite_risk_label"] = [
        _favorite_risk_label(score, favorite)
        for score, favorite in zip(ratings["favorite_risk_score"], is_favorite, strict=False)
    ]

    columns = [
        "team_name",
        "model_score_v2",
        "favorite_risk_score",
        "favorite_risk_label",
    ]
    return ratings.sort_values(
        ["favorite_risk_score", "model_score_v2", "team_name"],
        ascending=[False, False, True],
    ).reset_index(drop=True)[columns]


def compute_team_tiers(ratings_df: pd.DataFrame) -> pd.DataFrame:
    """Assign product-friendly team tiers from model_score_v2."""
    ratings = ratings_df.copy()
    if ratings.empty:
        return pd.DataFrame(columns=["team_name", "model_score_v2", "team_tier"])

    ratings["team_name"] = _team_name(ratings)
    ratings["model_score_v2"] = _numeric(ratings, "model_score_v2", "ranking_score")
    ratings["team_tier"] = ratings["model_score_v2"].map(_team_tier)
    return ratings.sort_values(
        ["model_score_v2", "team_name"],
        ascending=[False, True],
        na_position="last",
    ).reset_index(drop=True)[["team_name", "model_score_v2", "team_tier"]]


def _team_name(df: pd.DataFrame) -> pd.Series:
    if "model_team_name" in df.columns:
        return df["model_team_name"]
    if "team_name" in df.columns:
        return df["team_name"]
    return pd.Series([None] * len(df), index=df.index)


def _numeric(df: pd.DataFrame, column: str, fallback_column: str | None = None) -> pd.Series:
    if column in df.columns:
        return pd.to_numeric(df[column], errors="coerce")
    if fallback_column and fallback_column in df.columns:
        return pd.to_numeric(df[fallback_column], errors="coerce")
    return pd.Series([pd.NA] * len(df), index=df.index, dtype="Float64")


def _dark_horse_label(score: float) -> str:
    if score >= 78:
        return "Elite contender"
    if score >= 62:
        return "Strong dark horse"
    if score >= 45:
        return "Moderate upside"
    return "Low upside"


def _favorite_risk_label(score: float, is_favorite: bool) -> str:
    if not is_favorite:
        return "Not a favorite"
    if score >= 60:
        return "High risk favorite"
    if score >= 30:
        return "Medium risk favorite"
    return "Low risk favorite"


def _team_tier(score: float) -> str:
    if score is None or pd.isna(score):
        return "Tier 5 — Long Shots"
    if score >= 85:
        return "Tier 1 — Title Favorites"
    if score >= 75:
        return "Tier 2 — Contenders"
    if score >= 65:
        return "Tier 3 — Knockout Threats"
    if score >= 55:
        return "Tier 4 — Group Stage Fighters"
    return "Tier 5 — Long Shots"
