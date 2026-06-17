"""Weekly WC2026 model calibration from live result data."""

from __future__ import annotations

import argparse
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LIVE_RESULTS_PATH = PROJECT_ROOT / "data" / "processed" / "live" / "live_worldcup_open_results.csv"
PROCESSED_V4_DIR = PROJECT_ROOT / "data" / "processed" / "v4"
DIAGNOSTICS_DIR = PROCESSED_V4_DIR / "diagnostics"
MEXICO_TZ = ZoneInfo("America/Mexico_City")


def main() -> int:
    parser = argparse.ArgumentParser(description="Calibrate WC2026 model/ranking artifacts from live results.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--skip-train", action="store_true")
    parser.add_argument("--min-results", type=int, default=1)
    args = parser.parse_args()

    started = datetime.now(MEXICO_TZ)
    DIAGNOSTICS_DIR.mkdir(parents=True, exist_ok=True)
    logger = Logger(DIAGNOSTICS_DIR / f"wc2026_calibration_{started.strftime('%Y%m%d_%H%M%S')}.log")
    logger.log(f"WC2026 calibration started at {started.isoformat()}")
    logger.log(f"dry_run={args.dry_run} force={args.force} skip_train={args.skip_train}")

    force = ["--force"] if args.force else []
    dry = ["--dry-run"] if args.dry_run else []
    ingest_source = ["--source", "local_file", "--source-path", "data/processed/v4/international_matches_clean.csv"]
    if not (PROCESSED_V4_DIR / "international_matches_clean.csv").exists():
        ingest_source = ["--source", "local_worldcup_seed"]

    steps = [
        ["scripts/update_worldcup_results_from_open_data.py", *force, *dry],
        ["scripts/build_wc2026_live_group_standings.py", *force, *dry],
        ["scripts/calibrate_wc2026_live_ratings.py", *force, *dry],
        ["scripts/v4/ingest_international_results.py", *ingest_source, *force, *dry],
        ["scripts/v4/build_dynamic_elo_asof.py", *force, *dry],
        ["scripts/v4/build_team_form_asof_features.py", *force, *dry],
        ["scripts/v4/build_v4_feature_store.py", *force, *dry],
    ]
    if not args.skip_train:
        steps.append(["scripts/v4/train_v4_1_weighted_model.py", *dry])

    for step in steps:
        if not run_step(step, logger):
            logger.log("WC2026 calibration failed.")
            return 1

    if not args.dry_run:
        validate_outputs(args.min_results, logger)
    logger.log("WC2026 calibration finished successfully.")
    return 0


def run_step(step: list[str], logger: "Logger") -> bool:
    cmd = [sys.executable, *step]
    logger.log("[RUN] " + " ".join(cmd))
    completed = subprocess.run(cmd, cwd=PROJECT_ROOT, text=True, capture_output=True)
    if completed.stdout:
        logger.log(completed.stdout.strip())
    if completed.stderr:
        logger.log(completed.stderr.strip())
    logger.log(f"[EXIT] {completed.returncode}")
    return completed.returncode == 0


def validate_outputs(min_results: int, logger: "Logger") -> None:
    live = pd.read_csv(LIVE_RESULTS_PATH, low_memory=False)
    if len(live) < min_results:
        raise RuntimeError(f"Expected at least {min_results} live results, found {len(live)}")
    logger.log(f"[VALIDATE] live results rows={len(live)}")
    matches = pd.read_csv(PROCESSED_V4_DIR / "international_matches_clean.csv", low_memory=False)
    live_in_v4 = int((matches["source"] == "wikipedia_wc2026_open_results").sum()) if "source" in matches.columns else 0
    if live_in_v4 < len(live):
        raise RuntimeError(f"V4 clean matches only include {live_in_v4}/{len(live)} WC2026 live results")
    logger.log(f"[VALIDATE] WC2026 live rows in v4={live_in_v4}")
    required = [
        PROJECT_ROOT / "data" / "processed" / "live" / "live_worldcup_group_standings.csv",
        PROJECT_ROOT / "data" / "processed" / "live" / "live_worldcup_matchdays.csv",
        PROCESSED_V4_DIR / "team_dynamic_elo_asof.csv",
        PROCESSED_V4_DIR / "team_form_asof_features.csv",
        PROCESSED_V4_DIR / "match_feature_store_asof.csv",
        DIAGNOSTICS_DIR / "v4_1_weighted_softmax_weights.csv",
    ]
    for path in required:
        if not path.exists() or path.stat().st_size == 0:
            raise RuntimeError(f"Required calibration output missing: {path}")
        logger.log(f"[VALIDATE] {path.relative_to(PROJECT_ROOT).as_posix()} size={path.stat().st_size}")


class Logger:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, message: str) -> None:
        print(message)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(message + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
