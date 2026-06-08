"""Build team-level market value enrichment features."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.config import DEFAULT_ENCODING
from src.paths import ENRICHMENT_DATA_DIR, SCRAPERFC_EXTERNAL_DIR
from src.ratings import min_max_scale

PLAYER_MARKET_VALUES_PATH = SCRAPERFC_EXTERNAL_DIR / "player_market_values.csv"
SQUAD_MARKET_VALUES_PATH = SCRAPERFC_EXTERNAL_DIR / "squad_market_values.csv"
MARKET_VALUE_FEATURES_PATH = ENRICHMENT_DATA_DIR / "team_market_value_features.csv"
PLAYER_MARKET_VALUE_NORMALIZED_PATH = ENRICHMENT_DATA_DIR / "player_market_value.csv"

PLAYER_MARKET_VALUE_COLUMNS = [
    "player_id",
    "player_name",
    "team",
    "national_team",
    "market_value_eur",
    "source",
    "as_of_date",
]

MARKET_VALUE_FEATURE_COLUMNS = [
    "team_name",
    "squad_total_market_value",
    "squad_avg_market_value",
    "market_value_rank",
    "market_value_score",
    "market_value_coverage_score",
    "player_count_with_value",
    "market_value_status",
]


def load_market_value_inputs(
    player_path: Path | None = None,
    squad_path: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    player = _read_csv_if_exists(player_path or PLAYER_MARKET_VALUES_PATH)
    squad = _read_csv_if_exists(squad_path or SQUAD_MARKET_VALUES_PATH)
    return player, squad


def build_market_value_features(
    player_df: pd.DataFrame | None = None,
    squad_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    if (player_df is None or player_df.empty) and (squad_df is None or squad_df.empty):
        return pd.DataFrame(columns=MARKET_VALUE_FEATURE_COLUMNS)

    if squad_df is not None and not squad_df.empty and "team_name" in squad_df.columns:
        features = squad_df.copy()
        for column in ["squad_total_market_value", "squad_avg_market_value", "player_count"]:
            if column not in features.columns:
                features[column] = pd.NA
        features = features.rename(columns={"player_count": "player_count_with_value"})
        features = features[["team_name", "squad_total_market_value", "squad_avg_market_value", "player_count_with_value"]]
    else:
        player = player_df.copy() if player_df is not None else pd.DataFrame()
        if player.empty or not {"team_name", "market_value_eur"}.issubset(player.columns):
            return pd.DataFrame(columns=MARKET_VALUE_FEATURE_COLUMNS)
        player["market_value_eur"] = pd.to_numeric(player["market_value_eur"], errors="coerce")
        features = (
            player.groupby("team_name", dropna=False)
            .agg(
                squad_total_market_value=("market_value_eur", "sum"),
                squad_avg_market_value=("market_value_eur", "mean"),
                player_count_with_value=("market_value_eur", "count"),
            )
            .reset_index()
        )

    features["team_name"] = features["team_name"].astype(str).str.strip()
    features["squad_total_market_value"] = pd.to_numeric(features["squad_total_market_value"], errors="coerce")
    features["squad_avg_market_value"] = pd.to_numeric(features["squad_avg_market_value"], errors="coerce")
    features["player_count_with_value"] = pd.to_numeric(features["player_count_with_value"], errors="coerce").fillna(0).astype(int)
    features["market_value_score"] = min_max_scale(features["squad_total_market_value"], higher_is_better=True).round(2)
    features["market_value_rank"] = features["squad_total_market_value"].rank(ascending=False, method="first").astype("Int64")
    max_players = max(float(features["player_count_with_value"].max()), 1.0)
    features["market_value_coverage_score"] = (features["player_count_with_value"] / max_players * 100).clip(0, 100).round(2)
    features["market_value_status"] = features["player_count_with_value"].map(
        lambda count: "market_value_available" if int(count) > 0 else "missing_market_value"
    )
    return features[MARKET_VALUE_FEATURE_COLUMNS].sort_values("market_value_rank", na_position="last").reset_index(drop=True)


def save_market_value_features(features_df: pd.DataFrame, output_path: Path | None = None) -> Path:
    output = output_path or MARKET_VALUE_FEATURES_PATH
    output.parent.mkdir(parents=True, exist_ok=True)
    if features_df.empty:
        if output.exists():
            output.unlink()
        return output
    features_df.to_csv(output, index=False, encoding=DEFAULT_ENCODING)
    return output


def normalize_player_market_values(player_df: pd.DataFrame | None = None) -> pd.DataFrame:
    """Normalize optional player market value rows for product use."""
    if player_df is None or player_df.empty:
        return pd.DataFrame(columns=PLAYER_MARKET_VALUE_COLUMNS)
    df = player_df.copy()
    rename_map = {
        "team_name": "national_team",
        "club": "team",
        "club_team": "team",
        "value_eur": "market_value_eur",
        "source_updated_at": "as_of_date",
    }
    df = df.rename(columns={source: target for source, target in rename_map.items() if source in df.columns})
    for column in PLAYER_MARKET_VALUE_COLUMNS:
        if column not in df.columns:
            df[column] = pd.NA
    df["market_value_eur"] = pd.to_numeric(df["market_value_eur"], errors="coerce")
    if df["player_name"].isna().all() and {"given_name", "family_name"}.issubset(df.columns):
        df["player_name"] = (
            df["given_name"].fillna("").astype(str).str.strip()
            + " "
            + df["family_name"].fillna("").astype(str).str.strip()
        ).str.strip()
    df["source"] = df["source"].fillna("manual_csv")
    df["as_of_date"] = df["as_of_date"].fillna(pd.Timestamp.now(tz="UTC").date().isoformat())
    df = df[df["market_value_eur"].notna()].copy()
    return df[PLAYER_MARKET_VALUE_COLUMNS].drop_duplicates(["player_id", "player_name", "national_team"], keep="last")


def save_player_market_values(values_df: pd.DataFrame, output_path: Path | None = None) -> Path:
    """Write normalized player market values."""
    output = output_path or PLAYER_MARKET_VALUE_NORMALIZED_PATH
    output.parent.mkdir(parents=True, exist_ok=True)
    if values_df.empty:
        if output.exists():
            output.unlink()
        return output
    values_df.to_csv(output, index=False, encoding=DEFAULT_ENCODING)
    return output


def _read_csv_if_exists(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, encoding=DEFAULT_ENCODING)
