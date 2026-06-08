"""Professional ensemble model ratings v3."""

from __future__ import annotations

import pandas as pd

from src.fifa_ranking import build_fifa_strength_score, normalize_team_name_for_fifa_merge
from src.ratings import min_max_scale

FIFA_WEIGHT = 0.95
SUPPORTING_DATA_WEIGHT = 0.05
SUPPORTING_ELO_WEIGHT = 0.40
SUPPORTING_HISTORICAL_WEIGHT = 0.35
SUPPORTING_RELIABILITY_WEIGHT = 0.25
MISSING_FIFA_FALLBACK_FACTOR = 0.55


def build_model_ratings_v3(
    ratings_v2_df: pd.DataFrame,
    fifa_df: pd.DataFrame | None = None,
    elo_df: pd.DataFrame | None = None,
    aliases_df: pd.DataFrame | None = None,
    xg_features_df: pd.DataFrame | None = None,
    market_value_features_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Build ensemble_v3 ratings from FIFA, Elo, v2 and data quality."""
    ratings_v2 = ratings_v2_df.copy()
    if "model_team_name" not in ratings_v2.columns and "team_name" in ratings_v2.columns:
        ratings_v2["model_team_name"] = ratings_v2["team_name"]
    alias_map = _alias_map(aliases_df)
    ratings_v2["_team_key"] = ratings_v2["model_team_name"].map(lambda value: _mapped_key(value, alias_map))

    fifa = _prepare_fifa(fifa_df, alias_map)
    elo = _prepare_elo(elo_df, alias_map)
    keys = set(ratings_v2["_team_key"].dropna())
    keys.update(set(fifa["_team_key"].dropna()) if not fifa.empty else set())
    keys.update(set(elo["_team_key"].dropna()) if not elo.empty else set())
    base = pd.DataFrame({"_team_key": sorted(keys)})
    base = base.merge(ratings_v2, on="_team_key", how="left")
    if not fifa.empty:
        base = base.merge(fifa, on="_team_key", how="left", suffixes=("", "_fifa_v3"))
        for column in [
            "fifa_rank",
            "fifa_team_name",
            "fifa_points",
            "fifa_confederation",
            "fifa_last_updated",
            "fifa_source_url",
            "fifa_strength_score",
        ]:
            fifa_column = f"{column}_fifa_v3"
            if fifa_column in base.columns:
                if column in base.columns:
                    base[column] = base[fifa_column].combine_first(base[column])
                else:
                    base[column] = base[fifa_column]
                base = base.drop(columns=[fifa_column])
    if not elo.empty:
        base = base.merge(elo, on="_team_key", how="left")
    xg = _prepare_xg_features(xg_features_df, alias_map)
    market_value = _prepare_market_value_features(market_value_features_df, alias_map)
    if not xg.empty:
        base = base.merge(xg, on="_team_key", how="left")
    if not market_value.empty:
        base = base.merge(market_value, on="_team_key", how="left")

    fifa_team_names = base.get("fifa_team_name", pd.Series(pd.NA, index=base.index))
    base["team_name"] = base["model_team_name"].combine_first(fifa_team_names).combine_first(
        base["_team_key"].map(_display_name_from_key)
    )
    base["fifa_component"] = pd.to_numeric(base.get("fifa_strength_score"), errors="coerce")
    base["elo_component"] = pd.to_numeric(base.get("elo_score_0_100"), errors="coerce")
    base["historical_component"] = pd.to_numeric(base.get("model_score_v2"), errors="coerce").combine_first(
        pd.to_numeric(base.get("ranking_score"), errors="coerce")
    )
    if "reliability_score" in base.columns:
        reliability = pd.to_numeric(base["reliability_score"], errors="coerce")
    else:
        reliability = pd.Series(pd.NA, index=base.index, dtype="Float64")
    if reliability.dropna().empty:
        reliability = reliability.astype("Float64")
    elif reliability.max() <= 1:
        reliability = reliability * 100
    sample_quality = base.get("sample_size_label", pd.Series("", index=base.index)).map(_sample_quality)
    base["reliability_component"] = reliability.combine_first(sample_quality).fillna(45)
    base["data_quality_component"] = ((base["reliability_component"] * 0.70) + (sample_quality.fillna(45) * 0.30)).round(2)

    elo_support = base["elo_component"].combine_first(base["historical_component"]).combine_first(
        base["data_quality_component"]
    ).fillna(45)
    historical_support = base["historical_component"].combine_first(base["elo_component"]).combine_first(
        base["data_quality_component"]
    ).fillna(45)
    reliability_support = base["data_quality_component"].fillna(45)
    base_supporting_component = (
        elo_support * SUPPORTING_ELO_WEIGHT
        + historical_support * SUPPORTING_HISTORICAL_WEIGHT
        + reliability_support * SUPPORTING_RELIABILITY_WEIGHT
    ).round(2)
    base["recent_xg_score"] = _numeric_series(base, "recent_xg_score")
    base["market_value_score"] = _numeric_series(base, "market_value_score")
    xg_coverage = _numeric_series(base, "xg_coverage_score")
    market_coverage = _numeric_series(base, "market_value_coverage_score")
    base["enrichment_coverage_score"] = pd.concat([xg_coverage, market_coverage], axis=1).mean(axis=1, skipna=True)
    has_enrichment_input = not xg.empty or not market_value.empty
    if has_enrichment_input:
        xg_support = base["recent_xg_score"].combine_first(base_supporting_component)
        market_support = base["market_value_score"].combine_first(base_supporting_component)
        coverage_support = base["enrichment_coverage_score"].fillna(0)
        base["supporting_data_component"] = (
            base_supporting_component * 0.65
            + xg_support * 0.15
            + market_support * 0.15
            + coverage_support * 0.05
        ).round(2)
    else:
        base["supporting_data_component"] = base_supporting_component

    has_fifa = base["fifa_component"].notna()
    base["model_score_v3"] = (base["fifa_component"] * FIFA_WEIGHT + base["supporting_data_component"] * SUPPORTING_DATA_WEIGHT)
    base.loc[~has_fifa, "model_score_v3"] = (
        base.loc[~has_fifa, "supporting_data_component"] * MISSING_FIFA_FALLBACK_FACTOR
    )
    base["model_score_v3"] = base["model_score_v3"].round(2)
    base["model_score_v3"] = _apply_fifa_order_guard(base)
    base["model_score_v3_status"] = _status(base, has_enrichment_input=has_enrichment_input)
    base["model_score_v3_rank"] = base["model_score_v3"].rank(ascending=False, method="first").astype(int)
    base = base.sort_values(["model_score_v3", "team_name"], ascending=[False, True]).reset_index(drop=True)
    base["model_score_v3_rank"] = range(1, len(base) + 1)
    for column in ["avg_goals_for", "avg_goals_against", "adjusted_power_rating", "ranking_score", "matches_played"]:
        if column not in base.columns:
            base[column] = None
    base["avg_goals_for"] = pd.to_numeric(base["avg_goals_for"], errors="coerce").fillna(1.25)
    base["avg_goals_against"] = pd.to_numeric(base["avg_goals_against"], errors="coerce").fillna(1.25)
    base["adjusted_power_rating"] = pd.to_numeric(base["adjusted_power_rating"], errors="coerce").fillna(base["model_score_v3"])
    base["ranking_score"] = pd.to_numeric(base["ranking_score"], errors="coerce").fillna(base["model_score_v3"])
    base["matches_played"] = pd.to_numeric(base["matches_played"], errors="coerce").fillna(0).astype(int)
    if "is_model_eligible" not in base.columns:
        base["is_model_eligible"] = base["model_score_v3"].notna()
    if "sample_size_label" not in base.columns:
        base["sample_size_label"] = "fifa_only"

    columns = [
        "team_name",
        "model_team_name",
        "model_score_v3",
        "model_score_v3_rank",
        "model_score_v3_status",
        "fifa_component",
        "supporting_data_component",
        "recent_xg_score",
        "market_value_score",
        "enrichment_coverage_score",
        "elo_component",
        "historical_component",
        "reliability_component",
        "data_quality_component",
        "model_score_v2",
        "fifa_points",
        "fifa_rank",
        "fifa_team_name",
        "fifa_confederation",
        "elo_rating",
        "elo_rank",
        "sample_size_label",
        "matches_played",
        "avg_goals_for",
        "avg_goals_against",
        "adjusted_power_rating",
        "ranking_score",
        "reliability_score",
        "is_model_eligible",
    ]
    for column in columns:
        if column not in base.columns:
            base[column] = None
    base["model_team_name"] = base["team_name"]
    return base[columns]


def _prepare_fifa(fifa_df: pd.DataFrame | None, alias_map: dict[str | None, str | None]) -> pd.DataFrame:
    if fifa_df is None or fifa_df.empty:
        return pd.DataFrame()
    fifa = build_fifa_strength_score(fifa_df)
    fifa["_team_key"] = fifa["fifa_team_name"].map(lambda value: _mapped_key(value, alias_map))
    return fifa.drop_duplicates("_team_key", keep="first")


def _prepare_elo(elo_df: pd.DataFrame | None, alias_map: dict[str | None, str | None]) -> pd.DataFrame:
    if elo_df is None or elo_df.empty:
        return pd.DataFrame()
    elo = elo_df.copy()
    elo["_team_key"] = elo["team_name"].map(lambda value: _mapped_key(value, alias_map))
    return elo.drop_duplicates("_team_key", keep="first")


def _prepare_xg_features(xg_df: pd.DataFrame | None, alias_map: dict[str | None, str | None]) -> pd.DataFrame:
    if xg_df is None or xg_df.empty or "team_name" not in xg_df.columns:
        return pd.DataFrame()
    xg = xg_df.copy()
    xg["_team_key"] = xg["team_name"].map(lambda value: _mapped_key(value, alias_map))
    keep_columns = [
        "_team_key",
        "matches_with_xg",
        "xg_for_per_match",
        "xg_against_per_match",
        "xg_diff_per_match",
        "recent_xg_score",
        "xg_coverage_score",
        "xg_status",
    ]
    for column in keep_columns:
        if column not in xg.columns:
            xg[column] = pd.NA
    return xg[keep_columns].drop_duplicates("_team_key", keep="first")


def _prepare_market_value_features(
    market_value_df: pd.DataFrame | None,
    alias_map: dict[str | None, str | None],
) -> pd.DataFrame:
    if market_value_df is None or market_value_df.empty or "team_name" not in market_value_df.columns:
        return pd.DataFrame()
    market_value = market_value_df.copy()
    market_value["_team_key"] = market_value["team_name"].map(lambda value: _mapped_key(value, alias_map))
    keep_columns = [
        "_team_key",
        "squad_total_market_value",
        "squad_avg_market_value",
        "market_value_rank",
        "market_value_score",
        "market_value_coverage_score",
        "player_count_with_value",
        "market_value_status",
    ]
    for column in keep_columns:
        if column not in market_value.columns:
            market_value[column] = pd.NA
    return market_value[keep_columns].drop_duplicates("_team_key", keep="first")


def _alias_map(aliases_df: pd.DataFrame | None) -> dict[str | None, str | None]:
    if aliases_df is None or aliases_df.empty or not {"source_name", "canonical_name"}.issubset(aliases_df.columns):
        return {}
    return {
        normalize_team_name_for_fifa_merge(row.source_name): normalize_team_name_for_fifa_merge(row.canonical_name)
        for row in aliases_df.itertuples(index=False)
        if pd.notna(row.source_name) and pd.notna(row.canonical_name)
    }


def _mapped_key(value: object, alias_map: dict[str | None, str | None]) -> str | None:
    key = normalize_team_name_for_fifa_merge(value)
    return alias_map.get(key, key)


def _sample_quality(label: object) -> float:
    mapping = {
        "high_sample": 100,
        "medium_sample": 78,
        "low_sample": 55,
        "very_low_sample": 30,
        "no_sample": 20,
        "fifa_only": 45,
    }
    return mapping.get(str(label), 45)


def _numeric_series(df: pd.DataFrame, column: str) -> pd.Series:
    if column not in df.columns:
        return pd.Series(pd.NA, index=df.index, dtype="Float64")
    return pd.to_numeric(df[column], errors="coerce")


def _display_name_from_key(value: object) -> str | None:
    key = normalize_team_name_for_fifa_merge(value)
    if key is None:
        return None
    return " ".join(part.capitalize() for part in key.split())


def _status(df: pd.DataFrame, has_enrichment_input: bool = False) -> list[str]:
    statuses = []
    has_fifa = df["fifa_component"].notna()
    has_elo = df["elo_component"].notna()
    has_v2 = df["historical_component"].notna()
    has_xg = df.get("recent_xg_score", pd.Series(pd.NA, index=df.index)).notna()
    has_market = df.get("market_value_score", pd.Series(pd.NA, index=df.index)).notna()
    for fifa_ok, elo_ok, v2_ok, xg_ok, market_ok in zip(has_fifa, has_elo, has_v2, has_xg, has_market, strict=False):
        if has_enrichment_input and fifa_ok:
            if xg_ok and market_ok:
                statuses.append("fifa_dominant_full_enrichment")
            elif xg_ok and not market_ok:
                statuses.append("fifa_dominant_missing_market_value")
            elif market_ok and not xg_ok:
                statuses.append("fifa_dominant_missing_xg")
            else:
                statuses.append("fifa_dominant_fifa_only")
            continue
        if fifa_ok and elo_ok and v2_ok:
            statuses.append("fifa_dominant_full_data")
        elif fifa_ok and v2_ok and not elo_ok:
            statuses.append("fifa_dominant_missing_elo")
        elif fifa_ok and elo_ok and not v2_ok:
            statuses.append("fifa_dominant_missing_history")
        elif fifa_ok:
            statuses.append("fifa_dominant_fifa_only")
        else:
            statuses.append("insufficient_fifa_data")
    return statuses


def _apply_fifa_order_guard(df: pd.DataFrame) -> pd.Series:
    """Keep FIFA-ranked teams monotonic by FIFA rank while preserving conservative fallbacks."""
    scores = pd.to_numeric(df["model_score_v3"], errors="coerce").copy()
    fifa_rank = pd.to_numeric(df.get("fifa_rank", pd.Series(pd.NA, index=df.index)), errors="coerce")
    ranked_indexes = fifa_rank.dropna().sort_values(kind="mergesort").index
    previous_score: float | None = None
    for index in ranked_indexes:
        score = float(scores.loc[index])
        if previous_score is not None and score >= previous_score:
            score = max(previous_score - 0.01, 0.0)
            scores.loc[index] = score
        previous_score = score
    return scores.round(2)
