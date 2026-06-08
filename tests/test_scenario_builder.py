from pathlib import Path

import pandas as pd

from src.scenario_builder import (
    build_empty_world_cup_2026_template,
    build_scenario_from_group_mapping,
    scenario_to_csv_bytes,
    save_custom_scenario,
    validate_scenario_against_ratings,
    validate_scenario_format,
)


def _group_mapping() -> dict[str, list[str]]:
    teams = [f"Team {index:02d}" for index in range(1, 49)]
    return {
        f"Group {letter}": teams[index * 4 : (index + 1) * 4]
        for index, letter in enumerate("ABCDEFGHIJKL")
    }


def _valid_scenario() -> pd.DataFrame:
    return build_scenario_from_group_mapping(_group_mapping())


def test_validate_scenario_format_accepts_valid_48_team_scenario() -> None:
    validation = validate_scenario_format(_valid_scenario())

    assert validation["is_valid"] is True
    assert validation["team_count"] == 48
    assert validation["group_count"] == 12
    assert all(count == 4 for count in validation["teams_per_group"].values())


def test_validate_scenario_format_detects_less_than_48_teams() -> None:
    scenario = _valid_scenario().head(47)

    validation = validate_scenario_format(scenario)

    assert validation["is_valid"] is False
    assert any("48 teams" in error for error in validation["errors"])


def test_validate_scenario_format_detects_group_size_issue() -> None:
    scenario = _valid_scenario()
    scenario.loc[0, "group_name"] = "Group B"

    validation = validate_scenario_format(scenario)

    assert validation["is_valid"] is False
    assert any("4 teams" in error for error in validation["errors"])


def test_validate_scenario_format_detects_duplicate_teams() -> None:
    scenario = _valid_scenario()
    scenario.loc[1, "team_name"] = scenario.loc[0, "team_name"]

    validation = validate_scenario_format(scenario)

    assert validation["is_valid"] is False
    assert any("Duplicate teams" in error for error in validation["errors"])


def test_build_scenario_from_group_mapping_generates_48_rows() -> None:
    scenario = build_scenario_from_group_mapping(_group_mapping())

    assert len(scenario) == 48
    assert set(scenario.columns) == {
        "tournament_id",
        "tournament_name",
        "group_name",
        "team_name",
        "seed",
    }


def test_validate_scenario_against_ratings_reports_quality() -> None:
    scenario = _valid_scenario()
    ratings = pd.DataFrame(
        {
            "model_team_name": ["Team 01", "Team 02"],
            "is_model_eligible": [True, False],
            "sample_size_label": ["high_sample", "very_low_sample"],
            "model_score_v2_status": ["fifa_enhanced", "historical_fallback_no_fifa"],
        }
    )

    quality = validate_scenario_against_ratings(scenario, ratings)

    assert "Team 01" in quality["teams_found"]
    assert "Team 03" in quality["teams_missing"]
    assert quality["model_eligible_count"] == 1
    assert quality["non_model_eligible_teams"] == ["Team 02"]
    assert quality["very_low_sample_teams"] == ["Team 02"]
    assert quality["fifa_enhanced_count"] == 1
    assert quality["historical_fallback_teams"] == ["Team 02"]


def test_save_custom_scenario_writes_file(tmp_path: Path) -> None:
    output_path = save_custom_scenario(
        _valid_scenario(),
        "My Scenario",
        output_dir=tmp_path,
    )

    assert output_path.exists()
    assert output_path.name == "custom_my_scenario.csv"


def test_scenario_to_csv_bytes_returns_bytes() -> None:
    payload = scenario_to_csv_bytes(_valid_scenario())

    assert isinstance(payload, bytes)
    assert b"tournament_id" in payload


def test_empty_world_cup_2026_template_generates_48_rows() -> None:
    template = build_empty_world_cup_2026_template()

    assert len(template) == 48
    assert template["group_name"].nunique() == 12
    assert template.groupby("group_name")["seed"].count().eq(4).all()
