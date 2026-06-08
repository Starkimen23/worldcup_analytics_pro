"""Canonical team enrichment feature table for xG and market value."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src.config import DEFAULT_ENCODING
from src.fifa_ranking import normalize_team_name_for_fifa_merge
from src.paths import DIAGNOSTICS_DATA_DIR, ENRICHMENT_DATA_DIR

TEAM_ENRICHMENT_FEATURES_PATH = ENRICHMENT_DATA_DIR / "team_enrichment_features.csv"
TEAM_ENRICHMENT_UNMATCHED_PATH = DIAGNOSTICS_DATA_DIR / "team_enrichment_unmatched.csv"

TEAM_ENRICHMENT_COLUMNS = [
    "team",
    "team_normalized",
    "has_xg",
    "xg_for_per_match",
    "xg_against_per_match",
    "xg_diff_per_match",
    "shots_for_per_match",
    "goals_for_per_match",
    "xg_matches",
    "has_market_value",
    "squad_market_value_eur",
    "top26_market_value_eur",
    "avg_player_market_value_eur",
    "median_player_market_value_eur",
    "players_with_market_value",
    "xg_source",
    "market_source",
    "last_updated",
    "recent_xg_score",
    "market_value_score",
    "xg_coverage_score",
    "market_value_coverage_score",
]


@dataclass(frozen=True)
class TeamEnrichmentBuildResult:
    features: pd.DataFrame
    unmatched: pd.DataFrame


def build_team_enrichment_features(
    model_teams_df: pd.DataFrame,
    *,
    xg_features_df: pd.DataFrame | None = None,
    shots_xg_df: pd.DataFrame | None = None,
    team_market_value_df: pd.DataFrame | None = None,
    player_market_value_df: pd.DataFrame | None = None,
    aliases_df: pd.DataFrame | None = None,
) -> TeamEnrichmentBuildResult:
    """Build canonical enrichment rows aligned to model-team names."""
    model_teams = _prepare_model_teams(model_teams_df, aliases_df)
    xg = _prepare_xg(xg_features_df, shots_xg_df, aliases_df)
    market = _prepare_market(team_market_value_df, player_market_value_df, aliases_df)

    features = model_teams.merge(xg, on="team_normalized", how="left")
    features = features.merge(market, on="team_normalized", how="left")
    features["has_xg"] = features["xg_for_per_match"].notna()
    features["has_market_value"] = features["squad_market_value_eur"].notna() | features["top26_market_value_eur"].notna()
    features["last_updated"] = pd.Timestamp.now(tz="UTC").date().isoformat()

    for column in TEAM_ENRICHMENT_COLUMNS:
        if column not in features.columns:
            features[column] = pd.NA
    features = features[TEAM_ENRICHMENT_COLUMNS].sort_values("team").reset_index(drop=True)
    unmatched = _unmatched_sources(model_teams, xg, market)
    return TeamEnrichmentBuildResult(features=features, unmatched=unmatched)


def save_team_enrichment_features(
    features_df: pd.DataFrame,
    unmatched_df: pd.DataFrame,
    *,
    features_path: Path | None = None,
    unmatched_path: Path | None = None,
) -> tuple[Path, Path]:
    """Persist canonical enrichment and unmatched diagnostics."""
    output = features_path or TEAM_ENRICHMENT_FEATURES_PATH
    unmatched_output = unmatched_path or TEAM_ENRICHMENT_UNMATCHED_PATH
    output.parent.mkdir(parents=True, exist_ok=True)
    unmatched_output.parent.mkdir(parents=True, exist_ok=True)
    features_df.to_csv(output, index=False, encoding=DEFAULT_ENCODING)
    unmatched_df.to_csv(unmatched_output, index=False, encoding=DEFAULT_ENCODING)
    return output, unmatched_output


def load_team_enrichment_features(path: Path | None = None) -> pd.DataFrame:
    resolved = path or TEAM_ENRICHMENT_FEATURES_PATH
    if not resolved.exists():
        return pd.DataFrame(columns=TEAM_ENRICHMENT_COLUMNS)
    return pd.read_csv(resolved, encoding=DEFAULT_ENCODING)


def normalized_team_key(value: object, aliases_df: pd.DataFrame | None = None) -> str | None:
    key = normalize_team_name_for_fifa_merge(value)
    alias_map = _alias_map(aliases_df)
    return alias_map.get(key, key)


def _prepare_model_teams(model_teams_df: pd.DataFrame, aliases_df: pd.DataFrame | None) -> pd.DataFrame:
    if model_teams_df.empty:
        return pd.DataFrame(columns=["team", "team_normalized"])
    df = model_teams_df.copy()
    team_column = _first_existing_column(df, ["model_team_name", "team_name", "team"])
    if not team_column:
        raise ValueError("model_teams_df must include model_team_name, team_name or team.")
    df["team"] = df[team_column].astype(str).str.strip()
    df["team_normalized"] = df["team"].map(lambda value: normalized_team_key(value, aliases_df))
    df = df[df["team_normalized"].notna()].copy()
    return df[["team", "team_normalized"]].drop_duplicates("team_normalized", keep="first")


def _prepare_xg(
    xg_features_df: pd.DataFrame | None,
    shots_xg_df: pd.DataFrame | None,
    aliases_df: pd.DataFrame | None,
) -> pd.DataFrame:
    if xg_features_df is None or xg_features_df.empty or "team_name" not in xg_features_df.columns:
        return pd.DataFrame(columns=["team_normalized"])
    xg = xg_features_df.copy()
    xg["team_normalized"] = xg["team_name"].map(lambda value: normalized_team_key(value, aliases_df))
    shots = _team_shot_summary(shots_xg_df, aliases_df)
    xg = xg.merge(shots, on="team_normalized", how="left")
    xg["xg_source"] = "StatsBomb Open Data"
    rename = {"matches_with_xg": "xg_matches"}
    xg = xg.rename(columns=rename)
    keep = [
        "team_normalized",
        "xg_for_per_match",
        "xg_against_per_match",
        "xg_diff_per_match",
        "shots_for_per_match",
        "goals_for_per_match",
        "xg_matches",
        "xg_source",
        "recent_xg_score",
        "xg_coverage_score",
    ]
    for column in keep:
        if column not in xg.columns:
            xg[column] = pd.NA
    return xg[keep].drop_duplicates("team_normalized", keep="first")


def _prepare_market(
    team_market_value_df: pd.DataFrame | None,
    player_market_value_df: pd.DataFrame | None,
    aliases_df: pd.DataFrame | None,
) -> pd.DataFrame:
    direct = _team_market_summary(team_market_value_df, aliases_df)
    player = _player_market_summary(player_market_value_df, aliases_df)
    if direct.empty:
        market = player
    elif player.empty:
        market = direct
    else:
        market = direct.merge(player, on="team_normalized", how="outer", suffixes=("", "_player"))
        for column in ["players_with_market_value", "avg_player_market_value_eur", "median_player_market_value_eur", "top26_market_value_eur"]:
            player_column = f"{column}_player"
            if player_column in market.columns:
                market[column] = market[column].combine_first(market[player_column])
                market = market.drop(columns=[player_column])
    if market.empty:
        return pd.DataFrame(columns=["team_normalized"])
    market["market_source"] = market.get("market_source", pd.Series(pd.NA, index=market.index)).fillna("dcaribou/transfermarkt-datasets")
    keep = [
        "team_normalized",
        "squad_market_value_eur",
        "top26_market_value_eur",
        "avg_player_market_value_eur",
        "median_player_market_value_eur",
        "players_with_market_value",
        "market_source",
        "market_value_score",
        "market_value_coverage_score",
    ]
    for column in keep:
        if column not in market.columns:
            market[column] = pd.NA
    return market[keep].drop_duplicates("team_normalized", keep="first")


def _team_shot_summary(shots_xg_df: pd.DataFrame | None, aliases_df: pd.DataFrame | None) -> pd.DataFrame:
    if shots_xg_df is None or shots_xg_df.empty or not {"team_name", "match_id"}.issubset(shots_xg_df.columns):
        return pd.DataFrame(columns=["team_normalized", "shots_for_per_match", "goals_for_per_match"])
    shots = shots_xg_df.copy()
    shots["team_normalized"] = shots["team_name"].map(lambda value: normalized_team_key(value, aliases_df))
    shots["is_goal"] = shots.get("shot_outcome", pd.Series("", index=shots.index)).astype(str).eq("Goal")
    grouped = (
        shots.groupby("team_normalized", dropna=False)
        .agg(shots=("event_id", "count"), goals=("is_goal", "sum"), matches=("match_id", "nunique"))
        .reset_index()
    )
    grouped["shots_for_per_match"] = grouped["shots"] / grouped["matches"].replace(0, pd.NA)
    grouped["goals_for_per_match"] = grouped["goals"] / grouped["matches"].replace(0, pd.NA)
    return grouped[["team_normalized", "shots_for_per_match", "goals_for_per_match"]]


def _team_market_summary(team_market_value_df: pd.DataFrame | None, aliases_df: pd.DataFrame | None) -> pd.DataFrame:
    if team_market_value_df is None or team_market_value_df.empty or "team_name" not in team_market_value_df.columns:
        return pd.DataFrame(columns=["team_normalized"])
    df = team_market_value_df.copy()
    df["team_normalized"] = df["team_name"].map(lambda value: normalized_team_key(value, aliases_df))
    df["squad_market_value_eur"] = pd.to_numeric(df.get("squad_total_market_value"), errors="coerce")
    df["avg_player_market_value_eur"] = pd.to_numeric(df.get("squad_avg_market_value"), errors="coerce")
    df["players_with_market_value"] = pd.to_numeric(df.get("player_count_with_value"), errors="coerce")
    df["market_value_score"] = pd.to_numeric(df.get("market_value_score"), errors="coerce")
    df["market_value_coverage_score"] = pd.to_numeric(df.get("market_value_coverage_score"), errors="coerce")
    df["market_source"] = "dcaribou/transfermarkt-datasets"
    return df[
        [
            "team_normalized",
            "squad_market_value_eur",
            "avg_player_market_value_eur",
            "players_with_market_value",
            "market_value_score",
            "market_value_coverage_score",
            "market_source",
        ]
    ].drop_duplicates("team_normalized", keep="first")


def _player_market_summary(player_market_value_df: pd.DataFrame | None, aliases_df: pd.DataFrame | None) -> pd.DataFrame:
    if player_market_value_df is None or player_market_value_df.empty or "national_team" not in player_market_value_df.columns:
        return pd.DataFrame(columns=["team_normalized"])
    players = player_market_value_df.copy()
    players["team_normalized"] = players["national_team"].map(lambda value: normalized_team_key(value, aliases_df))
    players["market_value_eur"] = pd.to_numeric(players["market_value_eur"], errors="coerce")
    players = players.dropna(subset=["team_normalized", "market_value_eur"])
    if players.empty:
        return pd.DataFrame(columns=["team_normalized"])
    top26 = (
        players.sort_values(["team_normalized", "market_value_eur"], ascending=[True, False])
        .groupby("team_normalized", dropna=False)
        .head(26)
        .groupby("team_normalized", dropna=False)["market_value_eur"]
        .sum()
        .reset_index(name="top26_market_value_eur")
    )
    grouped = (
        players.groupby("team_normalized", dropna=False)
        .agg(
            avg_player_market_value_eur=("market_value_eur", "mean"),
            median_player_market_value_eur=("market_value_eur", "median"),
            players_with_market_value=("market_value_eur", "count"),
            market_source=("source", lambda values: ", ".join(sorted(set(values.dropna().astype(str))))),
        )
        .reset_index()
    )
    return grouped.merge(top26, on="team_normalized", how="left")


def _unmatched_sources(model_teams: pd.DataFrame, xg: pd.DataFrame, market: pd.DataFrame) -> pd.DataFrame:
    model_keys = set(model_teams["team_normalized"].dropna().astype(str))
    rows = []
    for source_name, df in [("xg", xg), ("market_value", market)]:
        if df.empty or "team_normalized" not in df.columns:
            continue
        unmatched = df[~df["team_normalized"].astype(str).isin(model_keys)].copy()
        for row in unmatched.to_dict("records"):
            rows.append(
                {
                    "source": source_name,
                    "team_normalized": row.get("team_normalized"),
                    "reason": "no_model_team_match",
                }
            )
    return pd.DataFrame(rows, columns=["source", "team_normalized", "reason"])


def _alias_map(aliases_df: pd.DataFrame | None) -> dict[str | None, str | None]:
    if aliases_df is None or aliases_df.empty or not {"source_name", "canonical_name"}.issubset(aliases_df.columns):
        return {}
    return {
        normalize_team_name_for_fifa_merge(row.source_name): normalize_team_name_for_fifa_merge(row.canonical_name)
        for row in aliases_df.itertuples(index=False)
        if pd.notna(row.source_name) and pd.notna(row.canonical_name)
    }


def _first_existing_column(df: pd.DataFrame, columns: list[str]) -> str | None:
    for column in columns:
        if column in df.columns:
            return column
    return None
