"""In-memory download helpers for Streamlit reports."""

from __future__ import annotations

import json
from typing import Any

import pandas as pd


def dataframe_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


def dict_json_bytes(data: dict[str, Any]) -> bytes:
    return json.dumps(data, indent=2, ensure_ascii=False, default=str).encode("utf-8")


def metrics_dataframe(data: dict[str, Any]) -> pd.DataFrame:
    rows = [
        {"metric": key, "value": value}
        for key, value in data.items()
        if not isinstance(value, (dict, list))
    ]
    return pd.DataFrame(rows)
