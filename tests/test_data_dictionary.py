import pandas as pd

from src.data_dictionary import (
    DATA_DICTIONARY_COLUMNS,
    build_data_dictionary_for_dataframe,
    infer_column_role,
    save_data_dictionary,
)


def test_infer_column_role_detects_team() -> None:
    assert infer_column_role("team_name") == "team"


def test_infer_column_role_prefers_id_for_player_id() -> None:
    assert infer_column_role("player_id") == "id"


def test_build_data_dictionary_for_dataframe_has_expected_columns() -> None:
    dataframe = pd.DataFrame(
        {
            "team_name": ["Brazil", None, "Argentina"],
            "goals": [2, 0, 1],
        }
    )

    data_dictionary = build_data_dictionary_for_dataframe(dataframe, "teams.csv")

    assert list(data_dictionary.columns) == DATA_DICTIONARY_COLUMNS
    assert len(data_dictionary) == 2
    assert data_dictionary.loc[0, "dataset"] == "teams.csv"
    assert data_dictionary.loc[0, "null_count"] == 1


def test_sample_values_handles_null_values() -> None:
    dataframe = pd.DataFrame({"player_name": [None, "Lionel Messi", None]})

    data_dictionary = build_data_dictionary_for_dataframe(dataframe, "players.csv")

    assert data_dictionary.loc[0, "sample_values"] == "Lionel Messi"


def test_save_data_dictionary_writes_to_tmp_path(tmp_path) -> None:
    output_path = tmp_path / "data_dictionary.csv"

    saved_path = save_data_dictionary(output_path)

    assert saved_path == output_path
    assert output_path.exists()
