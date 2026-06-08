import pandas as pd

from src.features import (
    build_team_historical_features,
    build_team_match_records,
    save_team_features,
)


def _mock_matches() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "match_id": ["M-01", "M-02"],
            "tournament_id": ["WC-2026", "WC-2026"],
            "tournament_name": ["2026 FIFA Men's World Cup"] * 2,
            "match_date": ["2026-06-11", "2026-06-12"],
            "stage_name": ["group stage", "final"],
            "home_team_id": ["T-01", "T-01"],
            "home_team_name": ["Brazil", "Brazil"],
            "away_team_id": ["T-02", "T-03"],
            "away_team_name": ["Argentina", "France"],
            "home_team_score": [2, 1],
            "away_team_score": [1, 1],
            "penalty_shootout": [0, 0],
            "extra_time": [0, 1],
            "winning_team_id": ["T-01", None],
            "winning_team_name": ["Brazil", None],
            "result": ["home team win", "draw"],
        }
    )


def test_build_team_match_records_generates_two_rows_per_match() -> None:
    records = build_team_match_records(_mock_matches())

    assert len(records) == 4


def test_build_team_match_records_calculates_goals_for_and_against() -> None:
    records = build_team_match_records(_mock_matches())
    brazil_first_match = records[
        (records["match_id"] == "M-01") & (records["team_id"] == "T-01")
    ].iloc[0]

    assert brazil_first_match["goals_for"] == 2
    assert brazil_first_match["goals_against"] == 1
    assert brazil_first_match["goal_difference"] == 1


def test_build_team_match_records_marks_win_loss_draw() -> None:
    records = build_team_match_records(_mock_matches())
    brazil_win = records[
        (records["match_id"] == "M-01") & (records["team_id"] == "T-01")
    ].iloc[0]
    argentina_loss = records[
        (records["match_id"] == "M-01") & (records["team_id"] == "T-02")
    ].iloc[0]
    france_draw = records[
        (records["match_id"] == "M-02") & (records["team_id"] == "T-03")
    ].iloc[0]

    assert bool(brazil_win["is_win"]) is True
    assert bool(argentina_loss["is_loss"]) is True
    assert bool(france_draw["is_draw"]) is True


def test_build_team_historical_features_calculates_match_outcomes() -> None:
    tables = {
        "dim_teams": pd.DataFrame(
            {
                "team_id": ["T-01", "T-02", "T-03"],
                "team_name": ["Brazil", "Argentina", "France"],
            }
        ),
        "dim_tournaments": pd.DataFrame(
            {
                "tournament_id": ["WC-2026"],
                "year": [2026],
                "winner": ["Brazil"],
                "runner_up": ["France"],
                "third_place": ["Argentina"],
                "fourth_place": [None],
            }
        ),
        "fact_matches": _mock_matches(),
        "fact_penalty_kicks": pd.DataFrame(
            {
                "team_id": ["T-01", "T-01", "T-02"],
                "converted": [1, 0, 1],
            }
        ),
    }

    features = build_team_historical_features(tables)
    brazil = features[features["team_id"] == "T-01"].iloc[0]

    assert isinstance(features, pd.DataFrame)
    assert brazil["matches_played"] == 2
    assert brazil["wins"] == 1
    assert brazil["draws"] == 1
    assert brazil["losses"] == 0
    assert brazil["tournaments_played"] == 1
    assert brazil["penalty_kicks_taken"] == 2
    assert brazil["penalty_kicks_converted"] == 1


def test_save_team_features_writes_file(tmp_path) -> None:
    features = pd.DataFrame({"team_id": ["T-01"], "matches_played": [1]})
    output_path = tmp_path / "team_historical_features.csv"

    saved_path = save_team_features(features, output_path)

    assert saved_path == output_path
    assert output_path.exists()
