from __future__ import annotations

import json

import pandas as pd

from src.reporting.exporters import (
    ensure_export_dir,
    export_dataframe_csv,
    export_dataframe_excel,
    export_dict_json,
    export_report_bundle,
    safe_filename,
)


def test_safe_filename_removes_problematic_characters():
    assert safe_filename("Brazil vs Germany: prediction/report") == "Brazil_vs_Germany_prediction_report"


def test_ensure_export_dir_creates_directory(tmp_path):
    output_dir = tmp_path / "exports"

    result = ensure_export_dir(output_dir)

    assert result.exists()
    assert result == output_dir


def test_export_dataframe_csv(tmp_path):
    df = pd.DataFrame({"team": ["Brazil"], "score": [1]})

    output_path = export_dataframe_csv(df, "rankings", tmp_path)

    assert output_path.exists()
    assert output_path.suffix == ".csv"


def test_export_dataframe_excel(tmp_path):
    df = pd.DataFrame({"team": ["Brazil"], "score": [1]})

    output_path = export_dataframe_excel(df, "rankings", tmp_path, sheet_name="Rankings")

    assert output_path.exists()
    assert output_path.suffix == ".xlsx"


def test_export_dict_json(tmp_path):
    output_path = export_dict_json({"team": "Brazil"}, "metadata", tmp_path)

    assert output_path.exists()
    assert json.loads(output_path.read_text(encoding="utf-8"))["team"] == "Brazil"


def test_export_report_bundle(tmp_path):
    paths = export_report_bundle(
        "sample bundle",
        {"summary": pd.DataFrame({"metric": ["prob"], "value": [0.5]})},
        {"report_type": "test"},
        tmp_path,
    )

    assert paths["metadata_json"].exists()
    assert paths["summary_csv"].exists()
    assert paths["excel"].exists()
