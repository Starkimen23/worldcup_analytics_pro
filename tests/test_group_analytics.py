import pandas as pd

from src.group_analytics import compute_group_strength, compute_team_group_context
from src.scenario_builder import build_scenario_from_group_mapping


def _scenario() -> pd.DataFrame:
    teams = [f"Team {index:02d}" for index in range(1, 49)]
    mapping = {
        f"Group {letter}": teams[index * 4 : (index + 1) * 4]
        for index, letter in enumerate("ABCDEFGHIJKL")
    }
    return build_scenario_from_group_mapping(mapping)


def _ratings() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "model_team_name": [f"Team {index:02d}" for index in range(1, 49)],
            "model_score_v2": list(range(96, 48, -1)),
        }
    )


def test_compute_group_strength_returns_difficulty_labels() -> None:
    result = compute_group_strength(_scenario(), _ratings())

    assert len(result) == 12
    assert "group_difficulty_score" in result.columns
    assert set(result["group_difficulty_label"]).issubset(
        {"Group of Death", "Very Hard", "Balanced", "Moderate", "Soft"}
    )


def test_compute_team_group_context_returns_projected_status() -> None:
    result = compute_team_group_context(_scenario(), _ratings())

    assert len(result) == 48
    assert "projected_group_status" in result.columns
    assert "Favorite to win group" in set(result["projected_group_status"])


def test_group_analytics_tolerates_missing_ratings() -> None:
    result = compute_group_strength(_scenario(), pd.DataFrame())

    assert result.empty
