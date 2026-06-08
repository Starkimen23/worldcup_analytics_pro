"""Build v4 squad/market features with explicit temporal flags."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import (  # noqa: E402
    PROCESSED_V4_DIR,
    PROJECT_ROOT,
    ensure_v4_dirs,
    normalize_team,
    read_csv_if_exists,
    rel,
    safe_float,
    write_csv,
    write_metadata,
)

OUTPUT_PATH = PROCESSED_V4_DIR / "team_squad_market_asof_features.csv"
TEAM_ENRICHMENT_PATH = PROJECT_ROOT / "data" / "processed" / "enrichment" / "team_enrichment_features.csv"
PLAYER_MARKET_PATH = PROJECT_ROOT / "data" / "processed" / "enrichment" / "player_market_value.csv"


def main() -> None:
    parser = argparse.ArgumentParser(description="Build v4 squad/market features with as-of flags.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--source", default="current_transfermarkt_open_snapshot", choices=["current_transfermarkt_open_snapshot"])
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    ensure_v4_dirs()
    if args.dry_run:
        print({"dry_run": True, "input": rel(TEAM_ENRICHMENT_PATH), "output": rel(OUTPUT_PATH), "forecast_only": True})
        return
    if OUTPUT_PATH.exists() and not args.force:
        print(f"exists: {rel(OUTPUT_PATH)} (use --force to overwrite)")
        return
    team_enrichment = read_csv_if_exists(TEAM_ENRICHMENT_PATH)
    player_market = read_csv_if_exists(PLAYER_MARKET_PATH)
    features = build_market_features(team_enrichment, player_market)
    write_csv(features, OUTPUT_PATH)
    write_metadata(
        "team_squad_market_asof_features",
        OUTPUT_PATH,
        args.source,
        rel(TEAM_ENRICHMENT_PATH),
        False,
        len(features),
        "Current market snapshot. Allowed for WC2026 forecast with disclaimer; excluded from leakage-free historical candidate.",
        extra={"leakage_safe_for_backtest": False, "forecast_only": True},
    )


def build_market_features(team_enrichment: pd.DataFrame, player_market: pd.DataFrame) -> pd.DataFrame:
    if team_enrichment.empty:
        return pd.DataFrame(
            columns=[
                "team",
                "team_normalized",
                "squad_market_value_asof",
                "top26_market_value_asof",
                "median_market_value_asof",
                "players_with_market_value",
                "star_dependency_index",
                "squad_depth_index",
                "top5_value_share",
                "age_profile",
                "club_strength_proxy",
                "feature_temporal_status",
                "leakage_safe_feature",
                "current_snapshot_feature",
                "forecast_only_feature",
            ]
        )
    player_groups = build_player_market_groups(player_market)
    rows = []
    for row in team_enrichment.to_dict("records"):
        team = row.get("team")
        key = normalize_team(team)
        group = player_groups.get(key, {})
        top5_share = group.get("top5_value_share")
        players_with_value = safe_float(row.get("players_with_market_value"), 0.0)
        rows.append(
            {
                "team": team,
                "team_normalized": key,
                "squad_market_value_asof": row.get("squad_market_value_eur"),
                "top26_market_value_asof": row.get("top26_market_value_eur"),
                "median_market_value_asof": row.get("median_player_market_value_eur"),
                "players_with_market_value": players_with_value,
                "star_dependency_index": top5_share,
                "squad_depth_index": round(min(players_with_value / 26.0, 1.0) * 100.0, 4),
                "top5_value_share": top5_share,
                "age_profile": pd.NA,
                "club_strength_proxy": pd.NA,
                "feature_temporal_status": "current_snapshot",
                "source": row.get("market_source") or "dcaribou/transfermarkt-datasets",
                "last_updated": row.get("last_updated"),
                "leakage_safe_feature": False,
                "current_snapshot_feature": True,
                "forecast_only_feature": True,
            }
        )
    return pd.DataFrame(rows)


def build_player_market_groups(player_market: pd.DataFrame) -> dict[str, dict[str, float]]:
    if player_market.empty:
        return {}
    team_col = "national_team" if "national_team" in player_market.columns else "team" if "team" in player_market.columns else None
    value_col = "market_value_eur" if "market_value_eur" in player_market.columns else None
    if not team_col or not value_col:
        return {}
    frame = player_market.copy()
    frame["team_key"] = frame[team_col].map(normalize_team)
    frame[value_col] = pd.to_numeric(frame[value_col], errors="coerce")
    output: dict[str, dict[str, float]] = {}
    for key, group in frame.dropna(subset=[value_col]).groupby("team_key"):
        values = group[value_col].sort_values(ascending=False).tolist()
        total = sum(values)
        output[key] = {"top5_value_share": round(sum(values[:5]) / total, 6) if total else 0.0}
    return output


if __name__ == "__main__":
    main()
