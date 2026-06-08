"""Dataset quality checks for generated CSV artifacts."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src.config import DEFAULT_ENCODING


@dataclass(frozen=True)
class EmptyDataset:
    path: Path
    columns: int
    reason: str


def find_empty_csv_datasets(root: Path) -> list[EmptyDataset]:
    """Return CSV files that exist but contain no data rows."""
    root = root.resolve()
    empty: list[EmptyDataset] = []
    for path in root.rglob("*.csv"):
        if not path.is_file():
            continue
        try:
            df = pd.read_csv(path, encoding=DEFAULT_ENCODING, nrows=1)
        except pd.errors.EmptyDataError:
            empty.append(EmptyDataset(path=path, columns=0, reason="zero_bytes_or_no_header"))
            continue
        except Exception as exc:
            empty.append(EmptyDataset(path=path, columns=0, reason=f"unreadable:{type(exc).__name__}"))
            continue
        if df.empty:
            empty.append(EmptyDataset(path=path, columns=len(df.columns), reason="header_only"))
    return empty


def remove_empty_csv_datasets(root: Path) -> list[EmptyDataset]:
    """Delete empty CSV datasets under root and return the removed files."""
    root = root.resolve()
    removed = []
    for dataset in find_empty_csv_datasets(root):
        resolved = dataset.path.resolve()
        if not resolved.is_relative_to(root):
            raise ValueError(f"Refusing to remove file outside root: {resolved}")
        resolved.unlink()
        removed.append(dataset)
    return removed
