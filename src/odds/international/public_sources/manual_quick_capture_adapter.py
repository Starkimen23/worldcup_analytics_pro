"""Manual World Cup 1X2 quick-capture loader."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.odds.international.public_sources.targeted_1x2 import normalize_saved_source_frame


SOURCE = "manual_quick_capture"


def load_manual_quick_capture_exports(
    path: str | Path,
    *,
    project_root: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load normalized quick-capture CSVs from manual_exports."""

    root = Path(path)
    if not root.exists():
        return pd.DataFrame(), pd.DataFrame()
    files = [root] if root.is_file() else sorted(root.rglob("normalized_worldcup_1x2_quick_capture*.csv"))
    frames: list[pd.DataFrame] = []
    warnings: list[dict[str, object]] = []
    for file_path in files:
        if not file_path.is_file() or file_path.suffix.casefold() != ".csv":
            continue
        source_file = _source_file(file_path, project_root)
        try:
            table = pd.read_csv(file_path, low_memory=False)
            frame, warning_frame = normalize_saved_source_frame(
                table,
                source=SOURCE,
                source_file=source_file,
                default_bookmaker="manual",
                default_odds_type="current_snapshot",
                default_is_closing=False,
                default_is_opening=False,
                default_diagnostic_only=True,
                source_quality_score=0.6,
            )
            frames.append(frame)
            if not warning_frame.empty:
                warnings.extend(warning_frame.to_dict("records"))
        except Exception as error:
            warnings.append(
                {
                    "source": SOURCE,
                    "source_file": source_file,
                    "warning": "manual_quick_capture_read_failed",
                    "detail": str(error),
                }
            )
    output = pd.concat([frame for frame in frames if not frame.empty], ignore_index=True) if frames else pd.DataFrame()
    return output, pd.DataFrame(warnings)


def _source_file(path: Path, project_root: Path | None) -> str:
    if project_root is not None:
        try:
            return str(path.resolve().relative_to(project_root.resolve()))
        except ValueError:
            pass
    return str(path)
