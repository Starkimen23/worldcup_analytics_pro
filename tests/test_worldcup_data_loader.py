from pathlib import Path

import pandas as pd

import src.worldcup_data_loader as loader


def test_load_worldcup_csv_accepts_stem_and_extension(tmp_path: Path, monkeypatch) -> None:
    data_dir = tmp_path / "data-csv"
    data_dir.mkdir()
    pd.DataFrame({"match_id": ["M1"], "match_date": ["2022-01-01"]}).to_csv(data_dir / "matches.csv", index=False)
    monkeypatch.setattr(loader, "RAW_DATA_DIR", tmp_path)

    by_stem = loader.load_worldcup_csv("matches")
    by_extension = loader.load_worldcup_csv("matches.csv")

    assert len(by_stem) == 1
    assert by_extension.iloc[0]["match_id"] == "M1"


def test_list_available_worldcup_csvs_detects_files(tmp_path: Path, monkeypatch) -> None:
    data_dir = tmp_path / "data-csv"
    data_dir.mkdir()
    pd.DataFrame({"team_id": ["T1"], "team_name": ["France"]}).to_csv(data_dir / "teams.csv", index=False)
    monkeypatch.setattr(loader, "RAW_DATA_DIR", tmp_path)

    inventory = loader.list_available_worldcup_csvs()
    teams_row = inventory[inventory["file_name"] == "teams.csv"].iloc[0]

    assert bool(teams_row["exists"]) is True
    assert teams_row["rows"] == 1


def test_build_worldcup_data_catalog_returns_metadata(tmp_path: Path, monkeypatch) -> None:
    data_dir = tmp_path / "data-csv"
    data_dir.mkdir()
    pd.DataFrame({"tournament_id": ["T1"], "start_date": ["1930-01-01"]}).to_csv(data_dir / "tournaments.csv", index=False)
    monkeypatch.setattr(loader, "RAW_DATA_DIR", tmp_path)

    catalog = loader.build_worldcup_data_catalog()

    assert "dataset" in catalog.columns
    assert "primary_date_column" in catalog.columns


def test_validate_worldcup_data_integrity_reports_missing(tmp_path: Path, monkeypatch) -> None:
    data_dir = tmp_path / "data-csv"
    data_dir.mkdir()
    pd.DataFrame({"tournament_id": ["T1"], "year": [1930]}).to_csv(data_dir / "tournaments.csv", index=False)
    monkeypatch.setattr(loader, "RAW_DATA_DIR", tmp_path)

    result = loader.validate_worldcup_data_integrity()

    assert result["files_present"] >= 1
    assert result["missing_files"]
    assert result["warnings"]
