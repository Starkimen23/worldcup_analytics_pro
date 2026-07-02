"""Run daily v4 model calibration/backtest only when inputs changed.

This wrapper keeps daily data refresh separate from model promotion. It may
refresh candidate metrics/weights after feature-store changes, but it never
marks a model as promoted.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
V4_SCRIPT_DIR = PROJECT_ROOT / "scripts" / "v4"
if str(V4_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(V4_SCRIPT_DIR))

from common import DEFAULT_ENCODING, DIAGNOSTICS_V4_DIR, rel  # noqa: E402

FEATURES_SUMMARY_PATH = DIAGNOSTICS_V4_DIR / "match_features_update_summary.json"
METRICS_PATH = DIAGNOSTICS_V4_DIR / "v4_1_weighted_softmax_metrics.csv"
ACCEPTANCE_PATH = DIAGNOSTICS_V4_DIR / "v4_1_weighted_softmax_acceptance.csv"
SUMMARY_PATH = DIAGNOSTICS_V4_DIR / "daily_model_calibration_summary.json"


def main() -> None:
    parser = argparse.ArgumentParser(description="Run daily model calibration/backtest gate.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--summary-path", type=Path, default=SUMMARY_PATH)
    args = parser.parse_args()

    summary = run_daily_model_calibration(
        dry_run=args.dry_run,
        force=args.force,
        summary_path=args.summary_path,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=True, sort_keys=True))


def run_daily_model_calibration(
    dry_run: bool = False,
    force: bool = False,
    summary_path: Path = SUMMARY_PATH,
) -> dict[str, Any]:
    feature_summary = read_json(FEATURES_SUMMARY_PATH)
    features_changed = bool(feature_summary.get("changed"))
    missing_metrics = not METRICS_PATH.exists() or not ACCEPTANCE_PATH.exists()
    should_run = force or features_changed or missing_metrics
    reason = calibration_reason(force, features_changed, missing_metrics)

    if should_run:
        run_training(dry_run=dry_run)

    summary = {
        "calibration_ran": bool(should_run),
        "reason": reason,
        "features_changed": features_changed,
        "missing_metrics": missing_metrics,
        "auto_promotion_enabled": False,
        "promotion_decision": "no_auto_promotion_from_daily_calibration",
        "evidence_files": [
            rel(path)
            for path in (METRICS_PATH, ACCEPTANCE_PATH)
            if path.exists() or should_run
        ],
    }
    if not dry_run:
        write_json_if_changed(summary, summary_path)
    return summary


def calibration_reason(force: bool, features_changed: bool, missing_metrics: bool) -> str:
    if force:
        return "forced"
    if features_changed:
        return "feature_store_changed"
    if missing_metrics:
        return "metrics_missing"
    return "no_feature_changes"


def run_training(dry_run: bool) -> None:
    cmd = [sys.executable, "scripts/v4/train_v4_1_weighted_model.py"]
    if dry_run:
        print(f"dry-run: would run {' '.join(cmd)}")
        return
    completed = subprocess.run(cmd, cwd=PROJECT_ROOT, text=True, capture_output=True, check=False)
    if completed.stdout:
        print(completed.stdout.strip())
    if completed.stderr:
        print(completed.stderr.strip(), file=sys.stderr)
    if completed.returncode != 0:
        raise SystemExit(completed.returncode)


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists() or path.stat().st_size == 0:
        return {}
    return json.loads(path.read_text(encoding=DEFAULT_ENCODING))


def write_json_if_changed(payload: dict[str, Any], path: Path) -> bool:
    text = json.dumps(payload, indent=2, ensure_ascii=True, sort_keys=True) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_text(encoding=DEFAULT_ENCODING) == text:
        return False
    path.write_text(text, encoding=DEFAULT_ENCODING)
    return True


if __name__ == "__main__":
    main()
