import pandas as pd

from src.player_analytics import build_player_summary, map_player_position


def test_player_position_mapping_uses_one_clean_position() -> None:
    assert map_player_position({"goal_keeper": 1}) == "Portero"
    assert map_player_position({"defender": 1}) == "Defensa"
    assert map_player_position({"midfielder": 1}) == "Mediocampista"
    assert map_player_position({"forward": 1}) == "Delantero"
    assert map_player_position({}) == "Sin posicion"


def test_player_summary_hides_raw_binary_columns() -> None:
    players = pd.DataFrame(
        {
            "player_id": ["P1"],
            "family_name": ["Test"],
            "given_name": ["Player"],
            "birth_date": ["1990-01-01"],
            "female": [0],
            "goal_keeper": [0],
            "defender": [0],
            "midfielder": [1],
            "forward": [0],
            "count_tournaments": [1],
            "list_tournaments": ["2022"],
        }
    )

    summary = build_player_summary(players, pd.DataFrame(), pd.DataFrame(), pd.DataFrame())

    assert "position" in summary.columns
    assert summary.loc[0, "position"] == "Mediocampista"
    for column in ["female", "goal_keeper", "defender", "midfielder", "forward"]:
        assert column not in summary.columns
