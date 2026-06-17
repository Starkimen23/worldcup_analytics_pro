"""Calibrate WC2026 model ratings with live group-stage results.

The adjustment is intentionally bounded and idempotent. It stores the pre-live
rating in a separate column and recomputes the live adjustment from the current
results CSV each time, so weekly runs do not double-count older matches.
"""

from __future__ import annotations

import argparse
import math
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.v4.common import normalize_team  # noqa: E402
from src.config import DEFAULT_ENCODING  # noqa: E402
from src.paths import LIVE_DATA_DIR, ensure_directories  # noqa: E402
from src.ratings import RATINGS_DATA_DIR  # noqa: E402

LIVE_RESULTS_PATH = LIVE_DATA_DIR / "live_worldcup_open_results.csv"
PRIMARY_RATINGS_PATH = RATINGS_DATA_DIR / "team_model_ratings_v31.csv"
MIRROR_RATINGS_PATH = RATINGS_DATA_DIR / "team_model_ratings.csv"
DIAGNOSTICS_PATH = RATINGS_DATA_DIR / "wc2026_live_rating_adjustments.csv"

BASE_SCORE_COLUMN = "model_score_v31_pre_wc2026_live"
LIVE_ADJUSTMENT_COLUMN = "wc2026_live_adjustment"
LIVE_MATCHES_COLUMN = "wc2026_live_matches"


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply bounded WC2026 live-result calibration to v3.1 ratings.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true", help="Overwrite rating outputs.")
    parser.add_argument("--k-factor", type=float, default=2.75)
    parser.add_argument("--max-adjustment", type=float, default=4.0)
    args = parser.parse_args()

    ensure_directories()
    if not LIVE_RESULTS_PATH.exists() or LIVE_RESULTS_PATH.stat().st_size == 0:
        raise FileNotFoundError(f"Missing live WC2026 results: {LIVE_RESULTS_PATH}")
    if not PRIMARY_RATINGS_PATH.exists():
        raise FileNotFoundError(f"Missing model ratings: {PRIMARY_RATINGS_PATH}")

    live = pd.read_csv(LIVE_RESULTS_PATH, encoding=DEFAULT_ENCODING, low_memory=False)
    primary = pd.read_csv(PRIMARY_RATINGS_PATH, encoding=DEFAULT_ENCODING, low_memory=False)
    calibrated, diagnostics = calibrate_ratings(
        primary,
        live,
        k_factor=args.k_factor,
        max_adjustment=args.max_adjustment,
    )

    print(f"live result rows={len(live)}")
    print(f"calibrated teams={(diagnostics[LIVE_MATCHES_COLUMN] > 0).sum()}")
    print(f"max abs adjustment={diagnostics[LIVE_ADJUSTMENT_COLUMN].abs().max():.4f}")
    if args.dry_run:
        print(f"dry-run: would write {PRIMARY_RATINGS_PATH}")
        print(f"dry-run: would write {MIRROR_RATINGS_PATH}")
        print(f"dry-run: would write {DIAGNOSTICS_PATH}")
        return 0
    if not args.force:
        raise SystemExit("Use --force to overwrite calibrated rating files.")

    calibrated.to_csv(PRIMARY_RATINGS_PATH, index=False, encoding=DEFAULT_ENCODING)
    calibrated.to_csv(MIRROR_RATINGS_PATH, index=False, encoding=DEFAULT_ENCODING)
    diagnostics.to_csv(DIAGNOSTICS_PATH, index=False, encoding=DEFAULT_ENCODING)
    print(f"written: {PRIMARY_RATINGS_PATH}")
    print(f"written: {MIRROR_RATINGS_PATH}")
    print(f"written: {DIAGNOSTICS_PATH}")
    return 0


def calibrate_ratings(
    ratings: pd.DataFrame,
    live_results: pd.DataFrame,
    *,
    k_factor: float = 2.75,
    max_adjustment: float = 4.0,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    required = {"home_team", "away_team", "home_score", "away_score"}
    missing = required - set(live_results.columns)
    if missing:
        raise ValueError(f"Live result file missing columns: {sorted(missing)}")
    if "model_score_v31" not in ratings.columns:
        raise ValueError("Ratings file must contain model_score_v31.")

    output = ratings.copy()
    if BASE_SCORE_COLUMN not in output.columns:
        output[BASE_SCORE_COLUMN] = pd.to_numeric(output["model_score_v31"], errors="coerce")
    output[BASE_SCORE_COLUMN] = pd.to_numeric(output[BASE_SCORE_COLUMN], errors="coerce").fillna(
        pd.to_numeric(output["model_score_v31"], errors="coerce")
    )

    lookup = _rating_lookup(output)
    adjustments: dict[int, float] = defaultdict(float)
    stats: dict[int, dict[str, Any]] = defaultdict(_empty_stats)
    skipped_rows = []

    clean_results = live_results.dropna(subset=["home_team", "away_team", "home_score", "away_score"]).copy()
    for row in clean_results.to_dict("records"):
        home_idx = lookup.get(normalize_team(row.get("home_team")))
        away_idx = lookup.get(normalize_team(row.get("away_team")))
        if home_idx is None or away_idx is None:
            skipped_rows.append(row)
            continue
        home_score = int(float(row["home_score"]))
        away_score = int(float(row["away_score"]))
        home_base = float(output.at[home_idx, BASE_SCORE_COLUMN])
        away_base = float(output.at[away_idx, BASE_SCORE_COLUMN])
        expected_home = _expected_home_from_scores(home_base, away_base)
        outcome_home = 1.0 if home_score > away_score else 0.5 if home_score == away_score else 0.0
        margin_multiplier = 1.0 + min(abs(home_score - away_score), 3) * 0.15
        delta = k_factor * margin_multiplier * (outcome_home - expected_home)
        adjustments[home_idx] += delta
        adjustments[away_idx] -= delta
        _add_match_stats(stats[home_idx], home_score, away_score)
        _add_match_stats(stats[away_idx], away_score, home_score)

    capped_adjustments = {
        idx: max(-max_adjustment, min(max_adjustment, adjustment))
        for idx, adjustment in adjustments.items()
    }
    output[LIVE_ADJUSTMENT_COLUMN] = [round(capped_adjustments.get(idx, 0.0), 4) for idx in output.index]
    output["wc2026_live_uncapped_adjustment"] = [round(adjustments.get(idx, 0.0), 4) for idx in output.index]
    output["model_score_v31"] = (
        output[BASE_SCORE_COLUMN].astype(float) + output[LIVE_ADJUSTMENT_COLUMN].astype(float)
    ).clip(lower=0, upper=100).round(2)
    output[LIVE_MATCHES_COLUMN] = [int(stats[idx]["matches"]) for idx in output.index]
    output["wc2026_live_points"] = [int(stats[idx]["points"]) for idx in output.index]
    output["wc2026_live_goal_difference"] = [int(stats[idx]["goal_difference"]) for idx in output.index]
    output["wc2026_live_last_updated"] = datetime.now(timezone.utc).isoformat()
    output["model_score_v31_rank"] = output["model_score_v31"].rank(method="dense", ascending=False).astype(int)
    if "model_score_v31_status" in output.columns:
        output["model_score_v31_status"] = (
            output["model_score_v31_status"].astype(str).str.replace(r"\+wc2026_live_calibrated.*", "", regex=True)
            + "+wc2026_live_calibrated"
        )

    diagnostics = output[
        [
            "team_name",
            "model_team_name",
            BASE_SCORE_COLUMN,
            LIVE_ADJUSTMENT_COLUMN,
            "wc2026_live_uncapped_adjustment",
            "model_score_v31",
            "model_score_v31_rank",
            LIVE_MATCHES_COLUMN,
            "wc2026_live_points",
            "wc2026_live_goal_difference",
        ]
    ].copy()
    diagnostics = diagnostics.sort_values([LIVE_ADJUSTMENT_COLUMN, "model_score_v31"], ascending=[False, False])
    if skipped_rows:
        print(f"warning: skipped live result rows without rating match={len(skipped_rows)}")
    return output, diagnostics


def _rating_lookup(ratings: pd.DataFrame) -> dict[str, int]:
    lookup: dict[str, int] = {}
    for idx, row in ratings.iterrows():
        for column in ("model_team_name", "team_name", "fifa_team_name"):
            value = row.get(column)
            key = normalize_team(value)
            if key and key not in lookup:
                lookup[key] = int(idx)
    return lookup


def _empty_stats() -> dict[str, int]:
    return {"matches": 0, "points": 0, "goal_difference": 0}


def _add_match_stats(stats: dict[str, int], goals_for: int, goals_against: int) -> None:
    stats["matches"] += 1
    stats["points"] += 3 if goals_for > goals_against else 1 if goals_for == goals_against else 0
    stats["goal_difference"] += goals_for - goals_against


def _expected_home_from_scores(home_score: float, away_score: float) -> float:
    scaled_gap = (home_score - away_score) * 8.0
    return 1.0 / (1.0 + math.pow(10.0, -scaled_gap / 400.0))


if __name__ == "__main__":
    raise SystemExit(main())
