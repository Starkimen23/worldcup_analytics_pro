"""Build team-level recent xG enrichment features."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.config import DEFAULT_ENCODING
from src.paths import ENRICHMENT_DATA_DIR, SCRAPERFC_EXTERNAL_DIR
from src.ratings import min_max_scale

XG_RECENT_PATH = SCRAPERFC_EXTERNAL_DIR / "xg_recent.csv"
XG_FEATURES_PATH = ENRICHMENT_DATA_DIR / "team_xg_features.csv"

XG_FEATURE_COLUMNS = [
    "team_name",
    "matches_with_xg",
    "xg_for_per_match",
    "xg_against_per_match",
    "xg_diff_per_match",
    "recent_xg_score",
    "xg_coverage_score",
    "xg_status",
]


def load_xg_input(path: Path | None = None) -> pd.DataFrame:
    input_path = path or XG_RECENT_PATH
    if not input_path.exists():
        return pd.DataFrame()
    return pd.read_csv(input_path, encoding=DEFAULT_ENCODING)


def build_xg_features(xg_df: pd.DataFrame | None = None, months_back: int = 12) -> pd.DataFrame:
    if xg_df is None or xg_df.empty or not {"team_name", "xg_for", "xg_against"}.issubset(xg_df.columns):
        return pd.DataFrame(columns=XG_FEATURE_COLUMNS)

    df = xg_df.copy()
    df["team_name"] = df["team_name"].astype(str).str.strip()
    df["xg_for"] = pd.to_numeric(df["xg_for"], errors="coerce")
    df["xg_against"] = pd.to_numeric(df["xg_against"], errors="coerce")
    if "match_date" in df.columns:
        dates = pd.to_datetime(df["match_date"], errors="coerce", utc=True)
        if dates.notna().any():
            cutoff = dates.max() - pd.DateOffset(months=months_back)
            df = df[dates >= cutoff]
    if df.empty:
        return pd.DataFrame(columns=XG_FEATURE_COLUMNS)

    grouped = (
        df.groupby("team_name", dropna=False)
        .agg(
            matches_with_xg=("xg_for", "count"),
            xg_for_per_match=("xg_for", "mean"),
            xg_against_per_match=("xg_against", "mean"),
        )
        .reset_index()
    )
    grouped["xg_diff_per_match"] = grouped["xg_for_per_match"] - grouped["xg_against_per_match"]
    grouped["recent_xg_score"] = min_max_scale(grouped["xg_diff_per_match"], higher_is_better=True).round(2)
    max_matches = max(float(grouped["matches_with_xg"].max()), 1.0)
    grouped["xg_coverage_score"] = (grouped["matches_with_xg"] / max_matches * 100).clip(0, 100).round(2)
    grouped["xg_status"] = grouped["matches_with_xg"].map(
        lambda count: "recent_xg_available" if int(count) > 0 else "missing_recent_xg"
    )
    numeric_cols = ["xg_for_per_match", "xg_against_per_match", "xg_diff_per_match"]
    grouped[numeric_cols] = grouped[numeric_cols].round(3)
    return grouped[XG_FEATURE_COLUMNS].sort_values("recent_xg_score", ascending=False).reset_index(drop=True)


def save_xg_features(features_df: pd.DataFrame, output_path: Path | None = None) -> Path:
    output = output_path or XG_FEATURES_PATH
    output.parent.mkdir(parents=True, exist_ok=True)
    if features_df.empty:
        if output.exists():
            output.unlink()
        return output
    features_df.to_csv(output, index=False, encoding=DEFAULT_ENCODING)
    return output
