"""Daily v4 data refresh orchestrator.

Designed for cron/GitHub Actions. External-source failures do not wipe existing
production artifacts; critical outputs are validated after the run.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROCESSED_V4_DIR = PROJECT_ROOT / "data" / "processed" / "v4"
PROCESSED_LIVE_DIR = PROJECT_ROOT / "data" / "processed" / "live"
DIAGNOSTICS_DIR = PROCESSED_V4_DIR / "diagnostics"
SNAPSHOT_DIR = PROCESSED_V4_DIR / "snapshots"
MEXICO_TZ = ZoneInfo("America/Mexico_City")

CRITICAL_OUTPUTS = {
    "live_worldcup_open_results": (PROCESSED_LIVE_DIR / "live_worldcup_open_results.csv", 1),
    "international_matches_clean": (PROCESSED_V4_DIR / "international_matches_clean.csv", 1000),
    "fifa_rankings_asof": (PROCESSED_V4_DIR / "fifa_rankings_asof.csv", 100),
    "team_dynamic_elo_asof": (PROCESSED_V4_DIR / "team_dynamic_elo_asof.csv", 1000),
    "team_current_elo": (PROCESSED_V4_DIR / "team_current_elo.csv", 100),
    "team_form_asof_features": (PROCESSED_V4_DIR / "team_form_asof_features.csv", 1000),
    "match_feature_store_asof": (PROCESSED_V4_DIR / "match_feature_store_asof.csv", 1000),
}


def load_script_env() -> None:
    """Load project env files only when this script is executed."""
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    load_dotenv(PROJECT_ROOT / "backend" / ".env", override=False)


def main() -> None:
    load_script_env()
    parser = argparse.ArgumentParser(description="Refresh v4 WC2026 data and feature store.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--max-live-requests", type=int, default=5)
    args = parser.parse_args()

    started = datetime.now(MEXICO_TZ)
    DIAGNOSTICS_DIR.mkdir(parents=True, exist_ok=True)
    log_path = DIAGNOSTICS_DIR / f"daily_update_{started.strftime('%Y%m%d_%H%M%S')}.log"
    logger = Logger(log_path)
    logger.log(f"Daily v4 update started at {started.isoformat()}")
    logger.log(f"dry_run={args.dry_run}")

    if not args.dry_run:
        snapshot_existing_outputs(logger, started)

    failures: list[str] = []
    steps = build_steps(args)
    for step in steps:
        ok = run_step(step, logger, dry_run=args.dry_run)
        if not ok and step["critical"]:
            failures.append(step["label"])

    validation_errors = validate_outputs(logger)
    failures.extend(validation_errors)

    if failures:
        logger.log("Daily v4 update failed: " + "; ".join(failures))
        raise SystemExit(1)

    logger.log("Daily v4 update finished successfully.")


def build_steps(args: argparse.Namespace) -> list[dict[str, object]]:
    force_or_dry = ["--dry-run"] if args.dry_run else ["--force"]
    dry_only = ["--dry-run"] if args.dry_run else []
    run_date = datetime.now(MEXICO_TZ).date().isoformat()
    world_cup_league = os.getenv("API_FOOTBALL_WORLD_CUP_LEAGUE_ID", "1")
    world_cup_season = os.getenv("API_FOOTBALL_WORLD_CUP_SEASON", "2026")
    steps: list[dict[str, object]] = []
    steps.append(
        {
            "label": "worldcup_open_results",
            "cmd": [
                sys.executable,
                "scripts/update_worldcup_results_from_open_data.py",
                *force_or_dry,
            ],
            "critical": True,
        }
    )
    if os.getenv("API_FOOTBALL_KEY"):
        steps.append(
            {
                "label": "live_worldcup_data",
                "cmd": [
                    sys.executable,
                    "scripts/update_worldcup_live_data.py",
                    "--date",
                    run_date,
                    "--league",
                    world_cup_league,
                    "--season",
                    world_cup_season,
                    "--max-requests",
                    str(args.max_live_requests),
                    *force_or_dry,
                ],
                "critical": False,
            }
        )
    else:
        steps.append({"label": "live_worldcup_data_skipped", "cmd": [], "critical": False})

    steps.extend(
        [
            {
                "label": "fifa_current_ranking",
                "cmd": [sys.executable, "scripts/update_fifa_ranking.py", "--prefer-fetch", *force_or_dry],
                "critical": False,
            },
            {
                "label": "api_football_pre_match",
                "cmd": [
                    sys.executable,
                    "scripts/v4/ingest_api_football_pre_match.py",
                    "--date",
                    run_date,
                    "--league",
                    world_cup_league,
                    "--season",
                    world_cup_season,
                    "--max-requests",
                    "4",
                    *force_or_dry,
                ],
                "critical": False,
            },
            {
                "label": "international_results",
                "cmd": [
                    sys.executable,
                    "scripts/v4/ingest_international_results.py",
                    "--source",
                    "martj42_github",
                    *force_or_dry,
                ],
                "critical": False,
            },
            {
                "label": "fifa_rankings",
                "cmd": [
                    sys.executable,
                    "scripts/v4/ingest_fifa_rankings_history.py",
                    "--source",
                    "dato_futbol_github",
                    *force_or_dry,
                ],
                "critical": False,
            },
            {
                "label": "squad_market",
                "cmd": [sys.executable, "scripts/v4/build_squad_market_asof_features.py", *force_or_dry],
                "critical": False,
            },
            {
                "label": "venue_context",
                "cmd": [sys.executable, "scripts/v4/build_venue_context.py", *force_or_dry],
                "critical": False,
            },
            {
                "label": "rest_travel_context",
                "cmd": [sys.executable, "scripts/v4/build_rest_travel_context.py", *force_or_dry],
                "critical": False,
            },
            {
                "label": "dynamic_elo",
                "cmd": [
                    sys.executable,
                    "scripts/update_dynamic_elo.py",
                    "--mode",
                    "incremental",
                    "--rebuild-on-backfill",
                    *dry_only,
                ],
                "critical": True,
            },
            {
                "label": "match_features",
                "cmd": [sys.executable, "scripts/build_match_features.py", "--mode", "incremental", *dry_only],
                "critical": True,
            },
            {
                "label": "temporal_leakage_tests",
                "cmd": [
                    sys.executable,
                    "-m",
                    "pytest",
                    "tests/test_international_results_ingest.py",
                    "tests/test_dynamic_elo.py",
                    "tests/test_no_temporal_leakage.py",
                    "--basetemp=.tmp/pytest-dynamic-elo",
                ],
                "critical": True,
            },
            {
                "label": "daily_model_calibration",
                "cmd": [sys.executable, "scripts/run_daily_model_calibration.py", *dry_only],
                "critical": True,
            },
            {
                "label": "daily_pipeline_report",
                "cmd": [sys.executable, "scripts/generate_daily_pipeline_report.py", *dry_only],
                "critical": True,
            },
            {
                "label": "runtime_artifacts",
                "cmd": [sys.executable, "scripts/build_runtime_artifacts.py", *dry_only],
                "critical": True,
            },
        ]
    )
    return steps


def run_step(step: dict[str, object], logger: "Logger", dry_run: bool) -> bool:
    label = str(step["label"])
    cmd = list(step["cmd"])  # type: ignore[arg-type]
    if not cmd:
        logger.log(f"[SKIP] {label}: API_FOOTBALL_KEY is not configured.")
        return True
    if dry_run:
        logger.log(f"[DRY] {label}: {' '.join(cmd)}")
        return True
    logger.log(f"[RUN] {label}: {' '.join(cmd)}")
    completed = subprocess.run(cmd, cwd=PROJECT_ROOT, text=True, capture_output=True)
    if completed.stdout:
        logger.log(completed.stdout.strip())
    if completed.stderr:
        logger.log(completed.stderr.strip())
    if completed.returncode == 0:
        logger.log(f"[OK] {label}")
        return True
    logger.log(f"[WARN] {label} exited with {completed.returncode}")
    if dry_run:
        return False
    return has_existing_critical_data(label)


def has_existing_critical_data(label: str) -> bool:
    fallback_labels = {"international_results", "fifa_rankings", "api_football_pre_match"}
    if label not in fallback_labels:
        return False
    return any(path.exists() and path.stat().st_size > 0 for path, _ in CRITICAL_OUTPUTS.values())


def snapshot_existing_outputs(logger: "Logger", started: datetime) -> None:
    target = SNAPSHOT_DIR / started.strftime("%Y%m%d_%H%M%S")
    for path, _ in CRITICAL_OUTPUTS.values():
        if path.exists() and path.stat().st_size > 0:
            target.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target / path.name)
            metadata = path.with_suffix(path.suffix + ".metadata.json")
            if metadata.exists():
                shutil.copy2(metadata, target / metadata.name)
    if target.exists():
        logger.log(f"snapshot_dir={target.relative_to(PROJECT_ROOT).as_posix()}")


def validate_outputs(logger: "Logger") -> list[str]:
    errors: list[str] = []
    for name, (path, min_rows) in CRITICAL_OUTPUTS.items():
        if not path.exists() or path.stat().st_size == 0:
            errors.append(f"{name}: missing")
            continue
        try:
            rows = len(pd.read_csv(path, usecols=[0], low_memory=False))
        except Exception as exc:
            errors.append(f"{name}: unreadable ({exc})")
            continue
        logger.log(f"[VALIDATE] {name}: rows={rows} min_rows={min_rows}")
        if rows < min_rows:
            errors.append(f"{name}: rows {rows} < {min_rows}")
    return errors


class Logger:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, message: str) -> None:
        print(message)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(message + "\n")


if __name__ == "__main__":
    main()
