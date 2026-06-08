import pandas as pd

from src.data_ingestion.transfermarkt_open_data import (
    _combine_direct_and_player_market_values,
    _national_team_market_value_rows,
    _player_market_value_squad_rows,
    normalize_transfermarkt_player_values,
)


def test_transfermarkt_values_normalize_latest_national_team_value() -> None:
    players = pd.DataFrame(
        {
            "player_id": [1, 2],
            "name": ["Kylian Mbappe", "Club-only Player"],
            "current_national_team_id": [3377, pd.NA],
            "current_club_id": [583, 1],
            "market_value_in_eur": [180_000_000, 1_000_000],
        }
    )
    valuations = pd.DataFrame(
        {
            "player_id": [1, 1],
            "date": ["2023-01-01", "2024-01-01"],
            "market_value_in_eur": [160_000_000, 190_000_000],
        }
    )
    national_teams = pd.DataFrame({"national_team_id": [3377], "name": ["France"]})
    clubs = pd.DataFrame({"club_id": [583], "name": ["Paris Saint-Germain"]})

    normalized = normalize_transfermarkt_player_values(players, valuations, national_teams, clubs)

    assert list(normalized["player_name"]) == ["Kylian Mbappe"]
    assert normalized.loc[0, "national_team"] == "France"
    assert normalized.loc[0, "team"] == "Paris Saint-Germain"
    assert normalized.loc[0, "market_value_eur"] == 190_000_000
    assert normalized.loc[0, "as_of_date"] == "2024-01-01"


def test_transfermarkt_team_values_use_direct_total_with_player_fallback() -> None:
    national_teams = pd.DataFrame(
        {
            "name": ["France", "Portugal"],
            "total_market_value": [pd.NA, 864_500_000],
            "squad_size": [25, 26],
        }
    )
    player_values = pd.DataFrame(
        {
            "player_id": [1, 2, 3],
            "player_name": ["A", "B", "C"],
            "national_team": ["France", "France", "Portugal"],
            "market_value_eur": [180_000_000, 100_000_000, 10_000_000],
        }
    )

    direct = _national_team_market_value_rows(national_teams)
    fallback = _player_market_value_squad_rows(player_values)
    combined = _combine_direct_and_player_market_values(direct, fallback)

    france = combined[combined["team_name"] == "France"].iloc[0]
    portugal = combined[combined["team_name"] == "Portugal"].iloc[0]
    assert france["squad_total_market_value"] == 280_000_000
    assert portugal["squad_total_market_value"] == 864_500_000
