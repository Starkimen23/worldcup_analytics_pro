"""Optional ScraperFC ingestion for recent xG and market values."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DEFAULT_ENCODING  # noqa: E402
from src.data_ingestion.scraperfc_client import ScraperFCClient  # noqa: E402
from src.data_provenance import build_provenance_record, save_provenance  # noqa: E402
from src.enrichment_features.market_value_features import (  # noqa: E402
    build_market_value_features,
    normalize_player_market_values,
    save_player_market_values,
    save_market_value_features,
)
from src.enrichment_features.xg_features import build_xg_features, save_xg_features  # noqa: E402
from src.paths import DIAGNOSTICS_DATA_DIR, PROCESSED_DATA_DIR, SCRAPERFC_EXTERNAL_DIR, ensure_directories  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest optional xG and market value enrichment data.")
    parser.add_argument("--provider", default="scraperfc")
    parser.add_argument("--season", default=None)
    parser.add_argument("--months-back", type=int, default=12)
    parser.add_argument("--teams", nargs="*", default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force-refresh", action="store_true")
    args = parser.parse_args()

    ensure_directories()
    teams = args.teams or _load_model_teams()
    client = ScraperFCClient(provider=args.provider)
    xg_result = client.ingest_recent_xg(teams=teams, season=args.season, months_back=args.months_back, dry_run=args.dry_run)
    market_result = client.ingest_player_market_values(teams=teams, season=args.season, dry_run=args.dry_run)
    coverage = client.build_coverage_report(teams, xg_result.data, market_result.data)

    xg_path = SCRAPERFC_EXTERNAL_DIR / "xg_recent.csv"
    player_market_path = SCRAPERFC_EXTERNAL_DIR / "player_market_values.csv"
    coverage_path = DIAGNOSTICS_DATA_DIR / "scraperfc_coverage_report.csv"

    print("ScraperFC enrichment ingestion")
    print(f"provider: {args.provider}")
    print(f"available: {client.is_available()}")
    print(f"teams: {len(teams)}")
    print(f"dry_run: {args.dry_run}")
    for warning in xg_result.warnings + market_result.warnings:
        print(f"warning: {warning}")

    if args.dry_run:
        print(f"would_write: {xg_path}")
        print(f"would_write: {player_market_path}")
        print(f"would_write: {coverage_path}")
        return

    SCRAPERFC_EXTERNAL_DIR.mkdir(parents=True, exist_ok=True)
    DIAGNOSTICS_DATA_DIR.mkdir(parents=True, exist_ok=True)
    _write_non_empty(xg_result.data, xg_path)
    _write_non_empty(market_result.data, player_market_path)
    coverage.to_csv(coverage_path, index=False, encoding=DEFAULT_ENCODING)
    xg_features = build_xg_features(xg_result.data, months_back=args.months_back)
    normalized_player_market = normalize_player_market_values(market_result.data)
    market_features = build_market_value_features(normalized_player_market.rename(columns={"national_team": "team_name"}), None)
    xg_features_path = save_xg_features(xg_features)
    market_features_path = save_market_value_features(market_features)
    player_market_path_normalized = save_player_market_values(normalized_player_market)
    provenance_path = save_provenance(
        [
            build_provenance_record(
                dataset="team_xg_features",
                source=xg_result.source,
                source_detail="ScraperFC adapter or manual_csv fallback",
                df=xg_features,
                value_column="recent_xg_score",
                limitations="ScraperFC coverage for national-team World Cup xG is provider-dependent; empty output means no provider data was available.",
            ),
            build_provenance_record(
                dataset="player_market_value",
                source=market_result.source,
                source_detail="ScraperFC adapter or manual_csv fallback",
                df=normalized_player_market,
                value_column="market_value_eur",
                limitations="Market values require a provider or manual CSV; no values are fabricated.",
            ),
            build_provenance_record(
                dataset="team_market_value_features",
                source=market_result.source,
                source_detail="Aggregated from normalized player market values",
                df=market_features,
                value_column="market_value_score",
                limitations="Team features are available only when player market values exist.",
            ),
        ]
    )
    print(f"written: {xg_path}")
    print(f"written: {player_market_path}")
    print(f"written: {coverage_path}")
    print(f"written: {xg_features_path}")
    print(f"written: {market_features_path}")
    print(f"written: {player_market_path_normalized}")
    print(f"written: {provenance_path}")


def _load_model_teams() -> list[str]:
    ratings_dir = PROCESSED_DATA_DIR / "ratings"
    for filename in ["team_model_ratings_v3.csv", "team_model_ratings_v2.csv", "team_model_ratings.csv"]:
        path = ratings_dir / filename
        if path.exists():
            df = pd.read_csv(path, encoding=DEFAULT_ENCODING)
            column = "model_team_name" if "model_team_name" in df.columns else "team_name"
            if column in df.columns:
                return df[column].dropna().astype(str).str.strip().tolist()
    return []


def _write_non_empty(df: pd.DataFrame, output_path: Path) -> None:
    if df.empty:
        if output_path.exists():
            output_path.unlink()
        print(f"not_written_empty: {output_path}")
        return
    df.to_csv(output_path, index=False, encoding=DEFAULT_ENCODING)


if __name__ == "__main__":
    main()
