"""WC2026 model calibration from completed live group-stage matchdays."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LIVE_RESULTS_PATH = PROJECT_ROOT / "data" / "processed" / "live" / "live_worldcup_open_results.csv"
LIVE_MATCHDAYS_PATH = PROJECT_ROOT / "data" / "processed" / "live" / "live_worldcup_matchdays.csv"
OFFICIAL_GROUPS_PATH = PROJECT_ROOT / "data" / "external" / "fifa" / "world_cup_2026_groups_official.csv"
CALIBRATION_STATE_PATH = PROJECT_ROOT / "data" / "processed" / "live" / "wc2026_calibration_state.json"
PROCESSED_V4_DIR = PROJECT_ROOT / "data" / "processed" / "v4"
DIAGNOSTICS_DIR = PROCESSED_V4_DIR / "diagnostics"
MEXICO_TZ = ZoneInfo("America/Mexico_City")


def main() -> int:
    parser = argparse.ArgumentParser(description="Calibrate WC2026 model/ranking artifacts from live results.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--skip-train", action="store_true")
    parser.add_argument("--min-results", type=int, default=1)
    parser.add_argument(
        "--only-new-complete-matchday",
        action="store_true",
        help="Calibrate only when every official group completed a new matchday.",
    )
    args = parser.parse_args()

    started = datetime.now(MEXICO_TZ)
    DIAGNOSTICS_DIR.mkdir(parents=True, exist_ok=True)
    logger = Logger(DIAGNOSTICS_DIR / f"wc2026_calibration_{started.strftime('%Y%m%d_%H%M%S')}.log")
    logger.log(f"WC2026 calibration started at {started.isoformat()}")
    logger.log(
        f"dry_run={args.dry_run} force={args.force} skip_train={args.skip_train} "
        f"only_new_complete_matchday={args.only_new_complete_matchday}"
    )

    force = ["--force"] if args.force else []
    dry = ["--dry-run"] if args.dry_run else []
    ingest_source = ["--source", "local_file", "--source-path", "data/processed/v4/international_matches_clean.csv"]
    if not (PROCESSED_V4_DIR / "international_matches_clean.csv").exists():
        ingest_source = ["--source", "local_worldcup_seed"]

    refresh_steps = [
        ["scripts/update_worldcup_results_from_open_data.py", *force, *dry],
        ["scripts/build_wc2026_live_group_standings.py", *force, *dry],
    ]
    calibration_steps = [
        ["scripts/calibrate_wc2026_live_ratings.py", *force, *dry],
        ["scripts/v4/ingest_international_results.py", *ingest_source, *force, *dry],
        ["scripts/v4/build_dynamic_elo_asof.py", *force, *dry],
        ["scripts/v4/build_team_form_asof_features.py", *force, *dry],
        ["scripts/v4/build_v4_feature_store.py", *force, *dry],
    ]
    if not args.skip_train:
        calibration_steps.append(["scripts/v4/train_v4_1_weighted_model.py", *dry])

    for step in refresh_steps:
        if not run_step(step, logger):
            logger.log("WC2026 calibration failed.")
            return 1

    complete_matchday = detect_latest_complete_matchday()
    previous_matchday = read_calibration_state().get("latest_complete_matchday", 0)
    logger.log(
        f"[MATCHDAY] latest_complete={complete_matchday} "
        f"last_calibrated={previous_matchday}"
    )
    if args.only_new_complete_matchday and complete_matchday <= int(previous_matchday or 0):
        logger.log("[SKIP] No new complete group-stage matchday to calibrate.")
        return 0

    for step in calibration_steps:
        if not run_step(step, logger):
            logger.log("WC2026 calibration failed.")
            return 1

    if not args.dry_run:
        validate_outputs(args.min_results, logger)
        write_calibration_state(complete_matchday)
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


def detect_latest_complete_matchday() -> int:
    if not LIVE_MATCHDAYS_PATH.exists() or not OFFICIAL_GROUPS_PATH.exists():
        return 0
    matchdays = pd.read_csv(LIVE_MATCHDAYS_PATH, low_memory=False)
    official_groups = pd.read_csv(OFFICIAL_GROUPS_PATH, low_memory=False)
    return latest_complete_group_matchday(matchdays, official_groups)


def latest_complete_group_matchday(
    matchdays: pd.DataFrame,
    official_groups: pd.DataFrame,
) -> int:
    required_matches = {"group_name", "matchday_in_group"}
    required_groups = {"group_name", "team_name"}
    if matchdays.empty or not required_matches.issubset(matchdays.columns):
        return 0
    if official_groups.empty or not required_groups.issubset(official_groups.columns):
        return 0

    group_sizes = official_groups.groupby("group_name")["team_name"].nunique()
    group_sizes = group_sizes[group_sizes > 0]
    if group_sizes.empty:
        return 0

    frame = matchdays.copy()
    frame["matchday_in_group"] = pd.to_numeric(frame["matchday_in_group"], errors="coerce")
    max_matchday = max(0, int(group_sizes.min()) - 1)
    latest_complete = 0
    for matchday in range(1, max_matchday + 1):
        counts = frame.loc[frame["matchday_in_group"] == matchday].groupby("group_name").size()
        is_complete = all(
            int(counts.get(group_name, 0)) >= int(team_count // 2)
            for group_name, team_count in group_sizes.items()
        )
        if not is_complete:
            break
        latest_complete = matchday
    return latest_complete


def read_calibration_state(path: Path = CALIBRATION_STATE_PATH) -> dict[str, object]:
    if not path.exists() or path.stat().st_size == 0:
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def write_calibration_state(complete_matchday: int, path: Path = CALIBRATION_STATE_PATH) -> None:
    live = pd.read_csv(LIVE_RESULTS_PATH, low_memory=False)
    dates = pd.to_datetime(live["match_date"], errors="coerce") if "match_date" in live.columns else pd.Series(dtype="datetime64[ns]")
    last_result_date = dates.max().date().isoformat() if not dates.empty and dates.notna().any() else None
    payload = {
        "latest_complete_matchday": int(complete_matchday),
        "result_rows": int(len(live)),
        "last_result_date": last_result_date,
        "calibrated_at": datetime.now(MEXICO_TZ).isoformat(),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)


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
