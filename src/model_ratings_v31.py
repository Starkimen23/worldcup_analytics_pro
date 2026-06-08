"""Conservative v3.1 ratings layer with optional real advanced signals."""

from __future__ import annotations

import pandas as pd

DEFAULT_ADVANCED_SIGNAL_WEIGHT = 0.10
DEFAULT_BASE_V3_WEIGHT = 0.90


def build_model_ratings_v31(
    ratings_v3_df: pd.DataFrame,
    xg_features_df: pd.DataFrame | None = None,
    market_value_features_df: pd.DataFrame | None = None,
    team_enrichment_features_df: pd.DataFrame | None = None,
    *,
    base_v3_weight: float = DEFAULT_BASE_V3_WEIGHT,
    xg_weight: float = 0.05,
    market_weight: float = 0.05,
) -> pd.DataFrame:
    """Build ensemble_v3_1 from v3 with coverage-aware advanced signals.

    If xG/market value signals are empty, v3.1 is an exact fallback to v3.
    """
    base = ratings_v3_df.copy()
    if "team_name" not in base.columns and "model_team_name" in base.columns:
        base["team_name"] = base["model_team_name"]
    if team_enrichment_features_df is not None and not team_enrichment_features_df.empty:
        base = _overlay_team_enrichment(base, team_enrichment_features_df)
    else:
        base = _overlay_feature(base, xg_features_df, "recent_xg_score")
        base = _overlay_feature(base, market_value_features_df, "market_value_score")
    base["model_score_v3"] = pd.to_numeric(base.get("model_score_v3"), errors="coerce")
    base["recent_xg_score"] = pd.to_numeric(base.get("recent_xg_score"), errors="coerce")
    base["market_value_score"] = pd.to_numeric(base.get("market_value_score"), errors="coerce")
    advanced = _weighted_advanced_signal(base, xg_weight=xg_weight, market_weight=market_weight)
    has_advanced = advanced.notna()
    base["advanced_signal_component"] = advanced
    base["model_score_v31"] = base["model_score_v3"]
    base.loc[has_advanced, "model_score_v31"] = (
        base.loc[has_advanced, "model_score_v3"] * base_v3_weight
        + base.loc[has_advanced, "recent_xg_score"].fillna(advanced.loc[has_advanced]) * xg_weight
        + base.loc[has_advanced, "market_value_score"].fillna(advanced.loc[has_advanced]) * market_weight
    )
    base["model_score_v31"] = base["model_score_v31"].round(2)
    base["model_score_v31_status"] = [
        _status(bool(row_has_advanced), bool(pd.notna(row_xg)), bool(pd.notna(row_market)))
        for row_has_advanced, row_xg, row_market in zip(
            has_advanced,
            base["recent_xg_score"],
            base["market_value_score"],
            strict=False,
        )
    ]
    base = base.sort_values(["model_score_v31", "team_name"], ascending=[False, True]).reset_index(drop=True)
    base["model_score_v31_rank"] = range(1, len(base) + 1)
    return base


def _weighted_advanced_signal(base: pd.DataFrame, *, xg_weight: float, market_weight: float) -> pd.Series:
    xg = pd.to_numeric(base.get("recent_xg_score"), errors="coerce")
    market = pd.to_numeric(base.get("market_value_score"), errors="coerce")
    weighted = xg.fillna(0) * xg_weight + market.fillna(0) * market_weight
    weights = xg.notna().astype(float) * xg_weight + market.notna().astype(float) * market_weight
    return (weighted / weights.replace(0, pd.NA)).astype("Float64")


def _overlay_feature(base: pd.DataFrame, feature_df: pd.DataFrame | None, score_column: str) -> pd.DataFrame:
    if feature_df is None or feature_df.empty or "team_name" not in feature_df.columns or score_column not in feature_df.columns:
        if score_column not in base.columns:
            base[score_column] = pd.NA
        return base
    overlay = feature_df[["team_name", score_column]].copy()
    overlay["team_name"] = overlay["team_name"].astype(str).str.strip()
    merged = base.merge(overlay, on="team_name", how="left", suffixes=("", "_v31_overlay"))
    overlay_column = f"{score_column}_v31_overlay"
    if overlay_column in merged.columns:
        merged[score_column] = pd.to_numeric(merged[overlay_column], errors="coerce").combine_first(
            pd.to_numeric(merged.get(score_column), errors="coerce")
        )
        merged = merged.drop(columns=[overlay_column])
    return merged


def _overlay_team_enrichment(base: pd.DataFrame, enrichment_df: pd.DataFrame) -> pd.DataFrame:
    if "team" not in enrichment_df.columns:
        return base
    overlay_columns = [
        "team",
        "team_normalized",
        "recent_xg_score",
        "market_value_score",
        "xg_coverage_score",
        "market_value_coverage_score",
        "xg_for_per_match",
        "xg_against_per_match",
        "xg_diff_per_match",
        "shots_for_per_match",
        "goals_for_per_match",
        "xg_matches",
        "squad_market_value_eur",
        "top26_market_value_eur",
        "avg_player_market_value_eur",
        "median_player_market_value_eur",
        "players_with_market_value",
        "xg_source",
        "market_source",
    ]
    overlay = enrichment_df[[column for column in overlay_columns if column in enrichment_df.columns]].copy()
    overlay = overlay.rename(columns={"team": "team_name"})
    merged = base.merge(overlay, on="team_name", how="left", suffixes=("", "_v31_enrichment"))
    for column in overlay.columns:
        if column == "team_name":
            continue
        enrichment_column = f"{column}_v31_enrichment"
        if enrichment_column in merged.columns:
            if column in merged.columns:
                merged[column] = merged[enrichment_column].combine_first(merged[column])
            else:
                merged[column] = merged[enrichment_column]
            merged = merged.drop(columns=[enrichment_column])
    return merged


def _status(has_advanced: bool, has_xg: bool, has_market: bool) -> str:
    if not has_advanced:
        return "fallback_v3_no_advanced_coverage"
    if has_xg and has_market:
        return "v31_xg_market_enriched"
    if has_xg:
        return "v31_xg_enriched_missing_market"
    return "v31_market_enriched_missing_xg"
