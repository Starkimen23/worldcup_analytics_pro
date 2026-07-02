"""Incrementally update v4 dynamic Elo artifacts.

The update is append-only for normal daily runs. If the source contains a new
historical/backfilled result before the latest processed Elo row, the script
fails with a clear rebuild instruction so downstream features do not silently
mix incompatible timelines.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
V4_SCRIPT_DIR = PROJECT_ROOT / "scripts" / "v4"
if str(V4_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(V4_SCRIPT_DIR))

from build_dynamic_elo_asof import (  # noqa: E402
    CURRENT_OUTPUT_PATH,
    OUTPUT_PATH,
    build_dynamic_elo,
    derive_current_elo,
    derive_rating_state,
    ensure_elo_match_keys,
    prepare_matches_for_elo,
    sort_elo_history,
    validate_no_temporal_leakage,
)
from common import (  # noqa: E402
    DEFAULT_ENCODING,
    DIAGNOSTICS_V4_DIR,
    PROCESSED_V4_DIR,
    ensure_v4_dirs,
    normalize_team,
    rel,
    write_csv,
    write_json,
    write_metadata,
)

INPUT_PATH = PROCESSED_V4_DIR / "international_matches_clean.csv"
SUMMARY_PATH = DIAGNOSTICS_V4_DIR / "dynamic_elo_update_summary.json"


def main() -> None:
    parser = argparse.ArgumentParser(description="Update dynamic team Elo artifacts.")
    parser.add_argument("--mode", choices=["incremental", "full-rebuild", "rebuild"], default="incremental")
    parser.add_argument("--input-path", type=Path, default=INPUT_PATH)
    parser.add_argument("--output-path", type=Path, default=OUTPUT_PATH)
    parser.add_argument("--current-path", type=Path, default=CURRENT_OUTPUT_PATH)
    parser.add_argument("--summary-path", type=Path, default=SUMMARY_PATH)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true", help="Alias for --mode rebuild.")
    parser.add_argument(
        "--rebuild-on-backfill",
        action="store_true",
        help="When incremental mode finds out-of-order new matches, run a full rebuild instead of failing.",
    )
    args = parser.parse_args()

    mode = "full-rebuild" if args.force else args.mode
    summary = update_dynamic_elo(
        mode=mode,
        input_path=args.input_path,
        output_path=args.output_path,
        current_path=args.current_path,
        summary_path=args.summary_path,
        dry_run=args.dry_run,
        rebuild_on_backfill=args.rebuild_on_backfill,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=True, sort_keys=True))


def update_dynamic_elo(
    mode: str = "incremental",
    input_path: Path = INPUT_PATH,
    output_path: Path = OUTPUT_PATH,
    current_path: Path = CURRENT_OUTPUT_PATH,
    summary_path: Path = SUMMARY_PATH,
    dry_run: bool = False,
    rebuild_on_backfill: bool = False,
) -> dict[str, Any]:
    ensure_v4_dirs()
    normalized_mode = "full-rebuild" if mode == "rebuild" else mode
    if normalized_mode not in {"incremental", "full-rebuild"}:
        raise ValueError(f"Unsupported update mode: {mode}")
    if not input_path.exists():
        raise FileNotFoundError(f"Missing input matches: {input_path}")

    matches = pd.read_csv(input_path, encoding=DEFAULT_ENCODING, low_memory=False)
    prepared_matches = prepare_matches_for_elo(matches)
    if prepared_matches.empty:
        raise ValueError(f"No valid matches found in {rel(input_path)}")

    existing_history = read_existing_history(output_path)
    if normalized_mode == "full-rebuild" or existing_history.empty:
        history = build_dynamic_elo(prepared_matches, start_index=1)
        validate_no_temporal_leakage(history)
        current = derive_current_elo(history)
        summary = build_summary(
            mode="full-rebuild" if normalized_mode == "full-rebuild" else "bootstrap",
            changed=True,
            new_matches=prepared_matches,
            history=history,
            output_path=output_path,
            current_path=current_path,
            summary_path=summary_path,
        )
        write_update_outputs(
            history=history,
            current=current,
            summary=summary,
            output_path=output_path,
            current_path=current_path,
            summary_path=summary_path,
            input_path=input_path,
            dry_run=dry_run,
        )
        return summary

    existing_history = ensure_elo_match_keys(existing_history)
    validate_no_temporal_leakage(existing_history)
    try:
        unprocessed = detect_unprocessed_matches(prepared_matches, existing_history)
    except OutOfOrderMatchesError as exc:
        if not rebuild_on_backfill:
            raise
        history = build_dynamic_elo(prepared_matches, start_index=1)
        validate_no_temporal_leakage(history)
        current = derive_current_elo(history)
        summary = build_summary(
            mode="full-rebuild",
            changed=True,
            new_matches=prepared_matches,
            history=history,
            output_path=output_path,
            current_path=current_path,
            summary_path=summary_path,
        )
        summary["reason"] = "incremental_backfill_detected"
        summary["backfill_match_count"] = exc.backfill_count
        summary["backfill_min_match_date"] = exc.min_match_date
        write_update_outputs(
            history=history,
            current=current,
            summary=summary,
            output_path=output_path,
            current_path=current_path,
            summary_path=summary_path,
            input_path=input_path,
            dry_run=dry_run,
        )
        return summary

    if unprocessed.empty:
        expected_current = derive_current_elo(existing_history)
        current_changed = not current_artifact_matches(expected_current, current_path)
        summary = build_summary(
            mode="incremental",
            changed=current_changed,
            new_matches=unprocessed,
            history=existing_history,
            output_path=output_path,
            current_path=current_path,
            summary_path=summary_path,
        )
        if current_changed:
            summary["updated_files"] = [rel(current_path), rel(summary_path)]
            write_current_only(
                current=expected_current,
                summary=summary,
                current_path=current_path,
                summary_path=summary_path,
                output_path=output_path,
                dry_run=dry_run,
            )
        return summary

    ratings, _, _, _, _ = derive_rating_state(existing_history)
    start_index = next_match_index(existing_history)
    new_history = build_dynamic_elo(
        unprocessed,
        initial_ratings=ratings,
        start_index=start_index,
    )
    combined_history = pd.concat([existing_history, new_history], ignore_index=True)
    combined_history = ensure_elo_match_keys(combined_history)
    validate_no_temporal_leakage(combined_history)
    current = derive_current_elo(combined_history)
    summary = build_summary(
        mode="incremental",
        changed=True,
        new_matches=unprocessed,
        history=combined_history,
        output_path=output_path,
        current_path=current_path,
        summary_path=summary_path,
    )
    write_update_outputs(
        history=combined_history,
        current=current,
        summary=summary,
        output_path=output_path,
        current_path=current_path,
        summary_path=summary_path,
        input_path=input_path,
        dry_run=dry_run,
    )
    return summary


def read_existing_history(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    return pd.read_csv(path, encoding=DEFAULT_ENCODING, low_memory=False)


class OutOfOrderMatchesError(ValueError):
    """Raised when incremental Elo sees unprocessed matches before the frontier."""

    def __init__(self, message: str, backfill_count: int, min_match_date: str | None) -> None:
        super().__init__(message)
        self.backfill_count = backfill_count
        self.min_match_date = min_match_date


def detect_unprocessed_matches(matches: pd.DataFrame, existing_history: pd.DataFrame) -> pd.DataFrame:
    history = sort_elo_history(ensure_elo_match_keys(existing_history))
    existing_keys = set(history["match_key"].astype(str))
    source_keys = set(matches["match_key"].astype(str))
    missing_from_source = sorted(existing_keys - source_keys)
    if missing_from_source:
        sample = ", ".join(missing_from_source[:5])
        raise ValueError(
            "The current source is missing already-processed Elo matches. "
            f"Sample: {sample}. Review the source and run --mode rebuild if this is intentional."
        )

    unprocessed = matches[~matches["match_key"].astype(str).isin(existing_keys)].copy()
    if unprocessed.empty:
        return unprocessed

    last_processed = history.iloc[-1]
    last_sort_key = chronological_sort_key(last_processed)
    backfill_rows = [
        str(row["match_key"])
        for row in unprocessed.to_dict("records")
        if chronological_sort_key(row) <= last_sort_key
    ]
    if backfill_rows:
        sample = ", ".join(backfill_rows[:5])
        backfill_frame = unprocessed[unprocessed["match_key"].astype(str).isin(backfill_rows)]
        min_match_date = None
        dates = pd.to_datetime(backfill_frame["match_date"], errors="coerce")
        if not dates.dropna().empty:
            min_match_date = dates.min().date().isoformat()
        raise OutOfOrderMatchesError(
            "Found unprocessed matches at or before the latest Elo timeline point. "
            f"Sample: {sample}. Run python scripts/update_dynamic_elo.py --mode full-rebuild "
            "after reviewing the source, otherwise incremental Elo would be order-dependent.",
            backfill_count=len(backfill_rows),
            min_match_date=min_match_date,
        )
    return unprocessed.sort_values(
        ["match_date_parsed", "home_team", "away_team", "match_key"]
    ).reset_index(drop=True)


def chronological_sort_key(row: pd.Series | dict[str, Any]) -> tuple[pd.Timestamp, str, str, str]:
    getter = row.get
    return (
        pd.to_datetime(getter("match_date"), errors="coerce"),
        str(getter("home_team")),
        str(getter("away_team")),
        str(getter("match_key")),
    )


def next_match_index(existing_history: pd.DataFrame) -> int:
    if "match_index" not in existing_history.columns:
        return len(existing_history) + 1
    max_index = pd.to_numeric(existing_history["match_index"], errors="coerce").max()
    if pd.isna(max_index):
        return len(existing_history) + 1
    return int(max_index) + 1


def current_artifact_matches(expected_current: pd.DataFrame, current_path: Path) -> bool:
    if not current_path.exists() or current_path.stat().st_size == 0:
        return False
    try:
        existing_current = pd.read_csv(current_path, encoding=DEFAULT_ENCODING, low_memory=False)
    except Exception:
        return False
    if list(existing_current.columns) != list(expected_current.columns):
        return False
    return existing_current.to_csv(index=False) == expected_current.to_csv(index=False)


def build_summary(
    mode: str,
    changed: bool,
    new_matches: pd.DataFrame,
    history: pd.DataFrame,
    output_path: Path,
    current_path: Path,
    summary_path: Path,
) -> dict[str, Any]:
    affected_teams = sorted(
        {
            str(team)
            for column in ("home_team", "away_team")
            if column in new_matches.columns
            for team in new_matches[column].dropna().tolist()
        }
    )
    min_date = None
    max_date = None
    if not new_matches.empty:
        dates = pd.to_datetime(new_matches["match_date"], errors="coerce")
        min_date = dates.min().date().isoformat()
        max_date = dates.max().date().isoformat()
    history_sorted = sort_elo_history(ensure_elo_match_keys(history))
    latest_processed_date = None
    latest_processed_index = None
    if not history_sorted.empty:
        latest = history_sorted.iloc[-1]
        latest_processed_date = str(latest.get("match_date"))
        latest_processed_index = int(float(latest.get("match_index", len(history_sorted))))
    updated_files = [rel(output_path), rel(current_path), rel(summary_path)] if changed else []
    return {
        "mode": mode,
        "changed": changed,
        "new_matches_processed": int(len(new_matches)),
        "min_processed_match_date": min_date,
        "max_processed_match_date": max_date,
        "affected_teams": affected_teams,
        "affected_team_count": len({normalize_team(team) for team in affected_teams}),
        "total_elo_rows": int(len(history)),
        "latest_processed_match_date": latest_processed_date,
        "latest_processed_match_index": latest_processed_index,
        "updated_files": updated_files,
    }


def write_update_outputs(
    history: pd.DataFrame,
    current: pd.DataFrame,
    summary: dict[str, Any],
    output_path: Path,
    current_path: Path,
    summary_path: Path,
    input_path: Path,
    dry_run: bool,
) -> None:
    write_csv(history, output_path, dry_run=dry_run)
    write_csv(current, current_path, dry_run=dry_run)
    write_metadata(
        "team_dynamic_elo_asof",
        output_path,
        "international_matches_clean",
        rel(input_path),
        dry_run,
        len(history),
        "Dynamic Elo is append-updated with pre-match ratings recorded before each result update.",
        extra={
            "mode": summary["mode"],
            "new_matches_processed": summary["new_matches_processed"],
            "current_elo_output_path": rel(current_path),
        },
    )
    write_metadata(
        "team_current_elo",
        current_path,
        "team_dynamic_elo_asof",
        rel(output_path),
        dry_run,
        len(current),
        "Current team Elo state derived from the latest post-match dynamic Elo row for each team.",
        extra={"mode": summary["mode"]},
    )
    write_json(summary, summary_path, dry_run=dry_run)


def write_current_only(
    current: pd.DataFrame,
    summary: dict[str, Any],
    current_path: Path,
    summary_path: Path,
    output_path: Path,
    dry_run: bool,
) -> None:
    write_csv(current, current_path, dry_run=dry_run)
    write_metadata(
        "team_current_elo",
        current_path,
        "team_dynamic_elo_asof",
        rel(output_path),
        dry_run,
        len(current),
        "Current team Elo state derived from the latest post-match dynamic Elo row for each team.",
        extra={"mode": summary["mode"], "new_matches_processed": 0},
    )
    write_json(summary, summary_path, dry_run=dry_run)


if __name__ == "__main__":
    main()
