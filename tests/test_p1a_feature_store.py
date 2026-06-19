from __future__ import annotations

import pandas as pd

from scripts.v4.build_p1a_feature_store import build_feature_store


def _matches() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"match_date": "2020-01-01", "home_team": "A", "away_team": "B", "home_score": 1, "away_score": 0, "tournament": "Friendly", "neutral": True, "match_importance": "friendly", "source": "test"},
            {"match_date": "2020-01-02", "home_team": "A", "away_team": "C", "home_score": 0, "away_score": 0, "tournament": "Qualifier", "neutral": True, "match_importance": "qualifier", "source": "test"},
            {"match_date": "2020-01-02", "home_team": "D", "away_team": "A", "home_score": 1, "away_score": 2, "tournament": "Qualifier", "neutral": True, "match_importance": "qualifier", "source": "test"},
            {"match_date": "2020-01-03", "home_team": "A", "away_team": "B", "home_score": 1, "away_score": 1, "tournament": "Copa America", "neutral": True, "match_importance": "major_tournament", "source": "test"},
        ]
    )


def _fifa() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"ranking_date": "2019-12-31", "team": team, "points": points, "rank": pd.NA, "team_normalized": team.casefold()}
            for team, points in (("A", 1600), ("B", 1500), ("C", 1400), ("D", 1300))
        ]
        + [
            {"ranking_date": "2020-01-02", "team": "A", "points": 9999, "rank": 1, "team_normalized": "a"},
            {"ranking_date": "2020-01-04", "team": "B", "points": 9999, "rank": 1, "team_normalized": "b"},
        ]
    )


def _market() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "team": team,
                "team_normalized": team.casefold(),
                "squad_market_value_asof": 100.0,
                "median_market_value_asof": 10.0,
                "top26_market_value_asof": 90.0,
                "last_updated": "2025-01-01",
            }
            for team in ("A", "B", "C", "D")
        ]
    )


def _shots() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"match_id": 99, "match_date": "2019-12-31", "home_team": "A", "away_team": "B", "team_name": "A", "statsbomb_xg": 0.7, "event_id": "a1"},
            {"match_id": 99, "match_date": "2019-12-31", "home_team": "A", "away_team": "B", "team_name": "B", "statsbomb_xg": 0.4, "event_id": "b1"},
            {"match_id": 100, "match_date": "2020-01-02", "home_team": "A", "away_team": "C", "team_name": "A", "statsbomb_xg": 9.0, "event_id": "future_same_day"},
        ]
    )


def _store() -> pd.DataFrame:
    return build_feature_store(_matches(), _fifa(), _market(), _shots())


def test_p1a_features_use_strict_prior_dates() -> None:
    store = _store()
    match_dates = pd.to_datetime(store["match_date"])
    for column in (
        "form_cutoff_home",
        "form_cutoff_away",
        "fifa_ranking_date_home",
        "fifa_ranking_date_away",
        "xg_cutoff_home",
        "xg_cutoff_away",
    ):
        cutoff = pd.to_datetime(store[column], errors="coerce")
        assert not (cutoff >= match_dates).fillna(False).any(), column


def test_same_day_matches_see_same_pre_day_state() -> None:
    store = _store()
    same_day = store[store["match_date"] == "2020-01-02"]
    first = same_day[same_day["home_team"] == "A"].iloc[0]
    second = same_day[same_day["away_team"] == "A"].iloc[0]
    assert first["last_10_points_home"] == second["last_10_points_away"] == 3.0
    assert first["elo_pre_home"] == second["elo_pre_away"]
    assert first["form_cutoff_home"] == second["form_cutoff_away"] == "2020-01-01"


def test_fifa_asof_ignores_same_day_and_future_snapshots() -> None:
    store = _store()
    january_second = store[(store["match_date"] == "2020-01-02") & (store["home_team"] == "A")].iloc[0]
    january_third = store[store["match_date"] == "2020-01-03"].iloc[0]
    assert january_second["fifa_points_home_pre"] == 1600
    assert january_third["fifa_points_home_pre"] == 9999
    assert january_third["fifa_ranking_date_away"] == "2019-12-31"


def test_market_is_always_forecast_only_for_historical_training() -> None:
    store = _store()
    assert store["has_market"].all()
    assert store["current_snapshot_feature"].all()
    assert not store["market_historical_training_eligible"].any()


def test_xg_same_day_event_is_not_visible_and_coverage_flags_are_explicit() -> None:
    store = _store()
    january_second = store[(store["match_date"] == "2020-01-02") & (store["home_team"] == "A")].iloc[0]
    assert january_second["xg_for_asof_home"] == 0.7
    assert january_second["xg_cutoff_home"] == "2019-12-31"
    assert {"has_elo", "has_fifa", "has_form", "has_market", "has_xg", "data_quality_score", "coverage_tier", "fallback_reason"}.issubset(store.columns)

