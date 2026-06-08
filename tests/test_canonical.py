import pandas as pd

from src.canonical import (
    build_dim_players,
    build_dim_teams,
    build_fact_matches,
    save_canonical_tables,
)


def test_build_dim_teams_returns_dataframe_with_slug() -> None:
    datasets = {
        "teams.csv": pd.DataFrame(
            {
                "team_id": ["T-01"],
                "team_name": ["Brazil"],
                "region_name": ["South America"],
                "confederation_id": ["CF-1"],
                "confederation_name": ["CONMEBOL"],
            }
        )
    }

    table = build_dim_teams(datasets)

    assert isinstance(table, pd.DataFrame)
    assert "team_slug" in table.columns
    assert table.loc[0, "team_slug"] == "brazil"


def test_build_dim_players_returns_dataframe() -> None:
    datasets = {
        "players.csv": pd.DataFrame(
            {
                "player_id": ["P-01"],
                "given_name": ["Lionel"],
                "family_name": ["Messi"],
                "birth_date": ["1987-06-24"],
                "forward": [1],
            }
        )
    }

    table = build_dim_players(datasets)

    assert isinstance(table, pd.DataFrame)
    assert table.loc[0, "player_name"] == "Lionel Messi"
    assert table.loc[0, "player_slug"] == "lionel-messi"


def test_build_fact_matches_returns_dataframe() -> None:
    datasets = {
        "matches.csv": pd.DataFrame(
            {
                "match_id": ["M-01"],
                "tournament_id": ["WC-2026"],
                "tournament_name": ["2026 FIFA Men's World Cup"],
                "home_team_id": ["T-01"],
                "home_team_name": ["Brazil"],
                "away_team_id": ["T-02"],
                "away_team_name": ["Argentina"],
                "home_team_score": [2],
                "away_team_score": [1],
                "home_team_win": [1],
                "away_team_win": [0],
            }
        )
    }

    table = build_fact_matches(datasets)

    assert isinstance(table, pd.DataFrame)
    assert table.loc[0, "winning_team_id"] == "T-01"
    assert table.loc[0, "winning_team_name"] == "Brazil"


def test_save_canonical_tables_writes_to_output_dir(tmp_path) -> None:
    tables = {"dim_teams": pd.DataFrame({"team_id": ["T-01"]})}

    output_paths = save_canonical_tables(tables, output_dir=tmp_path)

    assert "dim_teams" in output_paths
    assert output_paths["dim_teams"].exists()
