import pandas as pd

from src.data_ingestion.statsbomb_open_data import (
    _build_player_advanced_stats,
    _build_player_xg_features,
    _build_team_match_xg,
    _extract_advanced_events,
    _extract_shots,
)


def test_statsbomb_events_normalize_xg_and_player_stats() -> None:
    match = {
        "competition_name": "FIFA World Cup",
        "season_name": "2022",
        "match_id": 1,
        "match_date": "2022-12-18",
        "home_team": "Argentina",
        "away_team": "France",
        "home_score": 3,
        "away_score": 3,
    }
    events = [
        {
            "id": "shot-1",
            "type": {"name": "Shot"},
            "team": {"name": "Argentina"},
            "player": {"id": 10, "name": "Lionel Messi"},
            "position": {"name": "Center Forward"},
            "minute": 22,
            "second": 0,
            "shot": {"statsbomb_xg": 0.76, "outcome": {"name": "Goal"}, "body_part": {"name": "Left Foot"}, "type": {"name": "Penalty"}},
        },
        {
            "id": "pressure-1",
            "type": {"name": "Pressure"},
            "team": {"name": "Argentina"},
            "player": {"id": 10, "name": "Lionel Messi"},
        },
        {
            "id": "pass-1",
            "type": {"name": "Pass"},
            "team": {"name": "France"},
            "player": {"id": 7, "name": "Antoine Griezmann"},
            "pass": {"shot_assist": True},
        },
    ]

    shots = pd.DataFrame(_extract_shots(events, match))
    player_xg = _build_player_xg_features(shots)
    advanced = _build_player_advanced_stats(pd.DataFrame(_extract_advanced_events(events, match)))
    team_match_xg = _build_team_match_xg(shots, pd.DataFrame([match]))

    assert len(shots) == 1
    assert player_xg.loc[0, "player_name"] == "Lionel Messi"
    assert player_xg.loc[0, "xg"] == 0.76
    assert advanced.loc[advanced["player_name"] == "Lionel Messi", "pressures"].iloc[0] == 1
    assert advanced.loc[advanced["player_name"] == "Antoine Griezmann", "key_passes"].iloc[0] == 1
    assert team_match_xg.loc[team_match_xg["team_name"] == "Argentina", "xg_for"].iloc[0] == 0.76
