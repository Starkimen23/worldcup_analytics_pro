from __future__ import annotations

from src.match_distribution import MatchDistribution


def test_match_distribution_has_versioned_legacy_adapter() -> None:
    distribution = MatchDistribution(
        home_team="A",
        away_team="B",
        as_of="2020-01-01T00:00:00",
        model_version="v4",
        prediction_mode="historical_replay_asof",
        p_home_win=0.5,
        p_draw=0.25,
        p_away_win=0.25,
        expected_goals_home=None,
        expected_goals_away=None,
        sources={"data_cutoff": "2019-12-31T00:00:00"},
    )
    payload = distribution.to_dict()
    assert payload["contract_version"] == "match_distribution_v1"
    assert payload["prob_team_a_win"] == payload["p_home_win"]
    assert payload["poisson_lambdas"] == {"home": None, "away": None}
    assert payload["goal_lambdas"] == {"home": None, "away": None}
    assert payload["scoreline_matrix_source"] == "unavailable"
    assert payload["data_cutoff"] < payload["as_of"]
