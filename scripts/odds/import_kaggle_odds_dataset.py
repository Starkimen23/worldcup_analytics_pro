"""Import manually downloaded Kaggle odds datasets for international research."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.odds.international.club_detection import (  # noqa: E402
    add_club_detection_columns,
    exclude_possible_club_rows,
)
from src.odds.international.competition_mapping import filter_by_competition_scope  # noqa: E402
from src.odds.international.local_csv_adapter import load_local_csv_exports  # noqa: E402
from src.odds.international.local_xlsx_adapter import load_local_xlsx_exports  # noqa: E402


DEFAULT_INPUT = PROJECT_ROOT / "data" / "raw" / "odds" / "international" / "kaggle"
DEFAULT_AUDIT = PROJECT_ROOT / "data" / "processed" / "odds" / "kaggle_import_audit.csv"
DEFAULT_NORMALIZED = (
    PROJECT_ROOT / "data" / "raw" / "odds" / "international" / "kaggle" / "kaggle_normalized_odds.csv"
)
DEFAULT_ALIASES = PROJECT_ROOT / "data" / "mappings" / "national_team_aliases.yml"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Import local Kaggle odds datasets.")
    parser.add_argument("--input", default=str(DEFAULT_INPUT))
    parser.add_argument("--competition-scope", default="international", choices=["worldcup", "international", "all"])
    parser.add_argument("--audit-output", default=str(DEFAULT_AUDIT))
    parser.add_argument("--normalized-output", default=str(DEFAULT_NORMALIZED))
    parser.add_argument("--aliases", default=str(DEFAULT_ALIASES))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    normalized, audit = import_kaggle_dataset(
        _resolve(args.input),
        competition_scope=args.competition_scope,
        aliases_path=_resolve(args.aliases),
    )
    audit_output = _resolve(args.audit_output)
    normalized_output = _resolve(args.normalized_output)
    audit_output.parent.mkdir(parents=True, exist_ok=True)
    normalized_output.parent.mkdir(parents=True, exist_ok=True)
    audit.to_csv(audit_output, index=False, encoding="utf-8")
    normalized.to_csv(normalized_output, index=False, encoding="utf-8")
    print(f"written: {audit_output} rows={len(audit)}")
    print(f"written: {normalized_output} rows={len(normalized)}")
    return 0


def import_kaggle_dataset(
    input_path: Path,
    *,
    competition_scope: str,
    aliases_path: Path,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Import local Kaggle CSV/XLSX files and exclude club rows by default."""

    csv_frame, csv_warnings = load_local_csv_exports(input_path, project_root=PROJECT_ROOT)
    xlsx_frame, xlsx_warnings = load_local_xlsx_exports(input_path, project_root=PROJECT_ROOT)
    frame = pd.concat([csv_frame, xlsx_frame], ignore_index=True) if not csv_frame.empty or not xlsx_frame.empty else pd.DataFrame()
    warnings = pd.concat([csv_warnings, xlsx_warnings], ignore_index=True) if not csv_warnings.empty or not xlsx_warnings.empty else pd.DataFrame()
    audit_rows: list[dict[str, Any]] = []
    if frame.empty:
        return frame, pd.DataFrame(
            [{"source": "kaggle", "status": "no_rows", "input": str(input_path)}]
        )
    frame["source"] = "kaggle"
    frame = add_club_detection_columns(
        frame,
        aliases_path=aliases_path,
        competition_scope=competition_scope,
    )
    if competition_scope == "international":
        if "competition_type" not in frame.columns:
            frame["competition_type"] = ""
        no_comp_type = frame["competition_type"].fillna("").astype(str).str.strip().eq("")
        no_club = ~frame["possible_club"].astype(bool)
        frame.loc[no_comp_type & no_club, "competition_type"] = "other_international"
    scoped, scope_warnings = filter_by_competition_scope(frame, scope=competition_scope)
    filtered, club_warnings = exclude_possible_club_rows(
        scoped,
        competition_scope=competition_scope,
    )
    audit_rows.append(
        {
            "source": "kaggle",
            "status": "import_summary",
            "raw_rows": int(len(frame)),
            "scope_rows": int(len(scoped)),
            "normalized_rows": int(len(filtered)),
            "possible_club_rows": int(frame["possible_club"].astype(bool).sum()),
        }
    )
    for warning in [*scope_warnings, *club_warnings]:
        audit_rows.append({"source": "kaggle", "status": "warning", **warning})
    if not warnings.empty:
        audit_rows.extend({"status": "adapter_warning", **row} for row in warnings.to_dict("records"))
    return filtered, pd.DataFrame(audit_rows)


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    raise SystemExit(main())
