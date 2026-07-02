"""Incrementally rebuild Elo-dependent v4 match features."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
V4_SCRIPT_DIR = PROJECT_ROOT / "scripts" / "v4"
if str(V4_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(V4_SCRIPT_DIR))

from common import (  # noqa: E402
    DEFAULT_ENCODING,
    DIAGNOSTICS_V4_DIR,
    PROCESSED_V4_DIR,
    ensure_v4_dirs,
    rel,
    write_json,
)

ELO_PATH = PROCESSED_V4_DIR / "team_dynamic_elo_asof.csv"
FORM_PATH = PROCESSED_V4_DIR / "team_form_asof_features.csv"
FEATURE_STORE_PATH = PROCESSED_V4_DIR / "match_feature_store_asof.csv"
SUMMARY_PATH = DIAGNOSTICS_V4_DIR / "match_features_update_summary.json"


def main() -> None:
    parser = argparse.ArgumentParser(description="Build v4 match features incrementally.")
    parser.add_argument("--mode", choices=["incremental", "rebuild"], default="incremental")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true", help="Alias for --mode rebuild.")
    parser.add_argument("--summary-path", type=Path, default=SUMMARY_PATH)
    args = parser.parse_args()

    mode = "rebuild" if args.force else args.mode
    summary = build_match_features(
        mode=mode,
        dry_run=args.dry_run,
        summary_path=args.summary_path,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=True, sort_keys=True))


def build_match_features(
    mode: str = "incremental",
    dry_run: bool = False,
    summary_path: Path = SUMMARY_PATH,
) -> dict[str, Any]:
    ensure_v4_dirs()
    if mode not in {"incremental", "rebuild"}:
        raise ValueError(f"Unsupported feature build mode: {mode}")
    if not ELO_PATH.exists():
        raise FileNotFoundError(
            f"Missing dynamic Elo artifact: {rel(ELO_PATH)}. Run scripts/update_dynamic_elo.py first."
        )

    elo = pd.read_csv(ELO_PATH, encoding=DEFAULT_ENCODING, low_memory=False)
    form_current = bool(form_artifact_is_current(elo))
    store_current = bool(feature_store_artifact_is_current(elo))
    rebuild_form = mode == "rebuild" or not form_current
    rebuild_store = mode == "rebuild" or rebuild_form or not store_current

    summary = {
        "mode": mode,
        "changed": bool(rebuild_form or rebuild_store),
        "elo_rows": int(len(elo)),
        "form_current": form_current,
        "feature_store_current": store_current,
        "rebuilt_form_features": rebuild_form,
        "rebuilt_match_feature_store": rebuild_store,
        "updated_files": [],
    }

    if not rebuild_form and not rebuild_store:
        if not dry_run:
            write_json_if_changed(summary, summary_path)
        return summary

    if rebuild_form:
        run_python_script("scripts/v4/build_team_form_asof_features.py", dry_run=dry_run)
        summary["updated_files"].append(rel(FORM_PATH))
    if rebuild_store:
        run_python_script("scripts/v4/build_v4_feature_store.py", dry_run=dry_run)
        summary["updated_files"].append(rel(FEATURE_STORE_PATH))

    if not dry_run:
        summary["form_current"] = bool(form_artifact_is_current(elo))
        summary["feature_store_current"] = bool(feature_store_artifact_is_current(elo))
        summary["changed"] = bool(summary["updated_files"])
        summary["updated_files"].append(rel(summary_path))
        write_json(summary, summary_path, dry_run=False)
    return summary


def write_json_if_changed(payload: dict[str, Any], path: Path) -> bool:
    text = json.dumps(payload, indent=2, ensure_ascii=True, sort_keys=True) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_text(encoding=DEFAULT_ENCODING) == text:
        return False
    path.write_text(text, encoding=DEFAULT_ENCODING)
    return True


def run_python_script(script_path: str, dry_run: bool) -> None:
    cmd = [sys.executable, script_path, "--force"]
    if dry_run:
        print(f"dry-run: would run {' '.join(cmd)}")
        return
    completed = subprocess.run(
        cmd,
        cwd=PROJECT_ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    if completed.stdout:
        print(completed.stdout.strip())
    if completed.stderr:
        print(completed.stderr.strip(), file=sys.stderr)
    if completed.returncode != 0:
        raise SystemExit(completed.returncode)


def form_artifact_is_current(elo: pd.DataFrame) -> bool:
    form = read_csv_if_exists(FORM_PATH)
    if elo.empty or form.empty:
        return False
    if len(form) != len(elo) * 2:
        return False
    last_elo = elo.iloc[-1]
    tail = form.tail(2)
    return bool(
        set(tail["team"].astype(str)) == {str(last_elo["home_team"]), str(last_elo["away_team"])}
        and tail["match_date"].astype(str).eq(str(last_elo["match_date"])).all()
        and tail["home_team"].astype(str).eq(str(last_elo["home_team"])).all()
        and tail["away_team"].astype(str).eq(str(last_elo["away_team"])).all()
    )


def feature_store_artifact_is_current(elo: pd.DataFrame) -> bool:
    store = read_csv_if_exists(FEATURE_STORE_PATH)
    if elo.empty or store.empty:
        return False
    if len(store) != len(elo):
        return False
    return bool(row_signature(store.iloc[-1]) == row_signature(elo.iloc[-1]))


def row_signature(row: pd.Series) -> tuple[str, str, str, int, int]:
    return (
        str(row.get("match_date")),
        str(row.get("home_team")),
        str(row.get("away_team")),
        int(float(row.get("home_score"))),
        int(float(row.get("away_score"))),
    )


def read_csv_if_exists(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    return pd.read_csv(path, encoding=DEFAULT_ENCODING, low_memory=False)


if __name__ == "__main__":
    main()
