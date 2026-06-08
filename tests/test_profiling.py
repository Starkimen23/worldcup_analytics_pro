import pandas as pd

from src.profiling import profile_dataframe


def test_profile_dataframe_basic_counts() -> None:
    dataframe = pd.DataFrame(
        {
            "team_id": [1, 2, 2],
            "team_name": ["Brazil", "Argentina", "Argentina"],
            "match_date": ["2026-06-11", None, None],
        }
    )

    profile = profile_dataframe(dataframe, "teams.csv")

    assert profile["dataset_name"] == "teams.csv"
    assert profile["row_count"] == 3
    assert profile["column_count"] == 3
    assert profile["missing_values_by_column"]["match_date"] == 2
    assert profile["likely_id_columns"] == ["team_id"]
    assert profile["likely_date_columns"] == ["match_date"]


def test_profile_dataframe_detects_duplicate_rows() -> None:
    dataframe = pd.DataFrame(
        {
            "team_name": ["Brazil", "Brazil", "Argentina"],
            "goals": [2, 2, 1],
        }
    )

    profile = profile_dataframe(dataframe, "matches.csv")

    assert profile["duplicated_rows"] == 1
    assert profile["duplicated_pct"] == 33.33


def test_profile_dataframe_does_not_fail_with_empty_dataframe() -> None:
    dataframe = pd.DataFrame(columns=["team_name", "goals"])

    profile = profile_dataframe(dataframe, "empty.csv")

    assert profile["row_count"] == 0
    assert profile["column_count"] == 2
    assert profile["missing_values_by_column"] == {"team_name": 0, "goals": 0}
    assert profile["duplicated_rows"] == 0
