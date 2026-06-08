import pandas as pd

from src.elo_ratings import (
    build_elo_ratings,
    compute_match_outcome,
    expected_result,
    load_matches_for_elo,
    normalize_elo_scores,
    update_elo,
)


def _matches() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "match_date": ["2022-01-01", "2022-01-05", "2022-01-09"],
            "home_team_name": ["France", "Spain", "France"],
            "away_team_name": ["Spain", "Brazil", "Brazil"],
            "home_team_score": [2, 1, 0],
            "away_team_score": [1, 1, 3],
            "tournament_id": ["T1", "T1", "T1"],
            "tournament_name": ["Test Cup", "Test Cup", "Test Cup"],
        }
    )


def test_expected_result_is_between_zero_and_one() -> None:
    assert 0 < expected_result(1600, 1500) < 1
    assert expected_result(1600, 1500) > expected_result(1500, 1600)


def test_compute_match_outcome() -> None:
    assert compute_match_outcome(2, 1) == 1.0
    assert compute_match_outcome(1, 1) == 0.5
    assert compute_match_outcome(0, 1) == 0.0


def test_update_elo_moves_ratings_in_expected_direction() -> None:
    new_a, new_b = update_elo(1500, 1500, 2, 0)

    assert new_a > 1500
    assert new_b < 1500


def test_load_matches_for_elo_accepts_flexible_columns() -> None:
    flexible = pd.DataFrame(
        {
            "date": ["2022-01-01"],
            "team_1_name": ["A"],
            "team_2_name": ["B"],
            "team_1_score": [1],
            "team_2_score": [0],
        }
    )

    prepared = load_matches_for_elo(flexible)

    assert prepared.loc[0, "team_a"] == "A"
    assert prepared.loc[0, "score_a"] == 1


def test_build_elo_ratings_generates_ranked_dataframe() -> None:
    elo = build_elo_ratings(_matches())

    assert {"team_name", "elo_rating", "elo_rank", "elo_score_0_100"}.issubset(elo.columns)
    assert len(elo) == 3
    assert elo["elo_rank"].tolist() == [1, 2, 3]


def test_normalize_elo_scores_adds_zero_to_hundred_score() -> None:
    normalized = normalize_elo_scores(pd.DataFrame({"team_name": ["A", "B"], "elo_rating": [1600, 1400]}))

    assert normalized["elo_score_0_100"].max() == 100
    assert normalized["elo_score_0_100"].min() == 0
