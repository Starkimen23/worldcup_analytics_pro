"""Validate manually exported World Cup odds CSV/XLSX files."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.odds.international.local_csv_adapter import load_local_csv_exports  # noqa: E402
from src.odds.international.local_xlsx_adapter import load_local_xlsx_exports  # noqa: E402


DEFAULT_INPUT = PROJECT_ROOT / "data" / "raw" / "odds" / "international" / "manual_exports"
DEFAULT_REPORT = PROJECT_ROOT / "data" / "processed" / "odds" / "manual_worldcup_odds_validation.csv"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate manual World Cup odds exports.")
    parser.add_argument("--input", default=str(DEFAULT_INPUT))
    parser.add_argument("--output", default=str(DEFAULT_REPORT))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    input_path = _resolve(args.input)
    csv_frame, csv_warnings = load_local_csv_exports(input_path, project_root=PROJECT_ROOT)
    xlsx_frame, xlsx_warnings = load_local_xlsx_exports(input_path, project_root=PROJECT_ROOT)
    frame = pd.concat([csv_frame, xlsx_frame], ignore_index=True) if not csv_frame.empty or not xlsx_frame.empty else pd.DataFrame()
    warnings = pd.concat([csv_warnings, xlsx_warnings], ignore_index=True) if not csv_warnings.empty or not xlsx_warnings.empty else pd.DataFrame()
    rows = []
    if frame.empty:
        rows.append({"status": "no_rows", "detail": "No manual CSV/XLSX rows found."})
    else:
        required = ["match_date", "competition", "home_team_raw", "away_team_raw", "bookmaker", "market"]
        for column in required:
            missing = int(frame[column].isna().sum()) if column in frame.columns else len(frame)
            rows.append({"status": "missing_required", "field": column, "rows": missing})
        has_1x2 = frame[["odds_home", "odds_draw", "odds_away"]].notna().all(axis=1)
        rows.append({"status": "valid_1x2_rows", "rows": int(has_1x2.sum())})
        rows.append({"status": "invalid_1x2_rows", "rows": int((~has_1x2).sum())})
    if not warnings.empty:
        for warning in warnings.to_dict("records"):
            rows.append({"status": "warning", **warning})
    output = _resolve(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(output, index=False, encoding="utf-8")
    print(f"written: {output}")
    return 0


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
