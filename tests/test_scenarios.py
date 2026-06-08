from pathlib import Path

import pandas as pd
import pytest

from src.scenarios import (
    get_model_eligible_teams,
    load_scenario,
    suggest_replacement_teams,
    validate_scenario_teams_against_ratings,
)


def _ratings() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "model_team_name": ["Brazil", "Germany", "France", "Small Sample"],
            "is_model_eligible": [True, True, True, False],
            "sample_size_label": [
                "high_sample",
                "high_sample",
                "medium_sample",
                "very_low_sample",
            ],
            "ranking_score": [90.0, 85.0, 70.0, None],
            "matches_played": [100, 90, 50, 3],
            "rating_tier": ["Elite", "Strong", "Strong", "Long Shot"],
        }
    )


def test_load_scenario_raises_file_not_found(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_scenario(tmp_path / "missing.csv")


def test_validate_scenario_detects_duplicates() -> None:
    scenario = pd.DataFrame({"team_name": ["Brazil", "Brazil"]})

    validation = validate_scenario_teams_against_ratings(scenario, _ratings())

    assert validation["is_clean"] is False
    assert validation["duplicate_teams"] == ["Brazil"]


def test_validate_scenario_detects_missing_teams() -> None:
    scenario = pd.DataFrame({"team_name": ["Brazil", "Unknown"]})

    validation = validate_scenario_teams_against_ratings(scenario, _ratings())

    assert validation["is_clean"] is False
    assert validation["teams_missing_from_ratings"] == ["Unknown"]


def test_validate_scenario_detects_non_model_eligible() -> None:
    scenario = pd.DataFrame({"team_name": ["Brazil", "Small Sample"]})

    validation = validate_scenario_teams_against_ratings(scenario, _ratings())

    assert validation["is_clean"] is False
    assert validation["non_model_eligible_teams"] == ["Small Sample"]


def test_validate_scenario_detects_very_low_sample() -> None:
    scenario = pd.DataFrame({"team_name": ["Small Sample"]})

    validation = validate_scenario_teams_against_ratings(scenario, _ratings())

    assert validation["very_low_sample_teams"] == ["Small Sample"]


def test_get_model_eligible_teams_filters_correctly() -> None:
    eligible = get_model_eligible_teams(_ratings())

    assert "Small Sample" not in set(eligible["model_team_name"])
    assert eligible.iloc[0]["model_team_name"] == "Brazil"


def test_suggest_replacement_teams_excludes_existing_teams() -> None:
    scenario = pd.DataFrame({"team_name": ["Brazil", "Germany"]})

    suggestions = suggest_replacement_teams(scenario, _ratings())

    assert "Brazil" not in set(suggestions["model_team_name"])
    assert "Germany" not in set(suggestions["model_team_name"])
    assert list(suggestions["model_team_name"]) == ["France"]
