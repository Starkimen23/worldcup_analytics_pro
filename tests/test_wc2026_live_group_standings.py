import pandas as pd

from scripts.build_wc2026_live_group_standings import build_group_standings, build_matchdays


def test_live_group_standings_and_matchday_points() -> None:
    groups = pd.DataFrame(
        [
            {"group_name": "Group I", "team_name": "France"},
            {"group_name": "Group I", "team_name": "Senegal"},
            {"group_name": "Group I", "team_name": "Iraq"},
            {"group_name": "Group I", "team_name": "Norway"},
        ]
    )
    results = pd.DataFrame(
        [
            {
                "match_id": "WC2026-GI-049",
                "match_date": "2026-06-16",
                "group_name": "Group I",
                "home_team": "France",
                "away_team": "Senegal",
                "home_score": 3,
                "away_score": 1,
            },
            {
                "match_id": "WC2026-GI-054",
                "match_date": "2026-06-16",
                "group_name": "Group I",
                "home_team": "Iraq",
                "away_team": "Norway",
                "home_score": 1,
                "away_score": 4,
            },
        ]
    )

    standings = build_group_standings(groups, results)
    matchdays = build_matchdays(results)
    france = standings.loc[standings["team_name"] == "France"].iloc[0]
    norway = standings.loc[standings["team_name"] == "Norway"].iloc[0]

    assert int(france["points"]) == 3
    assert int(france["goal_difference"]) == 2
    assert int(norway["points"]) == 3
    assert int(norway["goal_difference"]) == 3
    assert set(matchdays["matchday_in_group"]) == {1}
    assert int(matchdays.loc[matchdays["home_team"] == "France", "home_points"].iloc[0]) == 3
