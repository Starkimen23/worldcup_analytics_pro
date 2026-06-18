from __future__ import annotations

import pandas as pd

from scripts.v4.backtest_served_payload import run_served_payload_backtest


def test_sample_backtest_passes_historical_asof_without_future() -> None:
    calls: list[dict] = []

    def predictor(team_a, team_b, **kwargs):
        calls.append(kwargs)
        return {
            "prob_team_a_win": 0.5,
            "prob_draw": 0.25,
            "prob_team_b_win": 0.25,
            "prediction_mode": kwargs["prediction_mode"],
            "as_of": kwargs["as_of"],
            "data_cutoff": "2019-12-31T00:00:00",
            "overlay_applied": False,
            "scoreline_source": "unavailable_asof_no_temporal_poisson_snapshot",
            "data_quality": {"fallback_used": False},
        }

    matches = pd.DataFrame(
        [
            {
                "match_date": "2020-01-01",
                "home_team": "A",
                "away_team": "B",
                "result": "home_win",
                "neutral": True,
                "match_importance": "friendly",
            }
        ]
    )
    predictions, summary = run_served_payload_backtest(
        matches,
        predictor=predictor,
        sample_size=1,
    )
    assert len(predictions) == 1
    assert calls[0]["prediction_mode"] == "historical_replay_asof"
    assert calls[0]["live_overlay_enabled"] is False
    assert summary["strictly_before_as_of"] is True

