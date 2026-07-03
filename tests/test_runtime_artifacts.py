from __future__ import annotations

import json

import pytest

from src import runtime_artifacts as artifacts


def test_runtime_artifact_build_is_deterministic_and_point_in_time(tmp_path, monkeypatch) -> None:
    matches = tmp_path / "matches.csv"
    elo = tmp_path / "elo.csv"
    weights = tmp_path / "weights.csv"
    metadata = tmp_path / "metadata.json"
    current_elo = tmp_path / "current_elo.csv"
    feature_store = tmp_path / "feature_store.csv"
    form = tmp_path / "form.csv"
    live = tmp_path / "live.csv"
    calibration = tmp_path / "calibration.json"
    ratings = tmp_path / "ratings.csv"

    matches.write_text(
        "\n".join(
            [
                "match_date,home_team,away_team,home_score,away_score,match_importance,source",
                "2026-06-01,Mexico,Canada,2,1,qualifier,unit",
                "2026-06-10,Mexico,USA,1,1,friendly,wc2026_open_results",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    elo.write_text(
        "\n".join(
            [
                "match_date,home_team,away_team,elo_pre_home,elo_pre_away,elo_post_home,elo_post_away",
                "2026-06-01,Mexico,Canada,1500,1500,1510,1490",
                "2026-06-10,Mexico,USA,1510,1500,1512,1498",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    feature_rows = [
        "intercept",
        "elo_diff",
        "form_points_diff",
        "form_goal_diff",
        "opponent_elo_diff",
        "rest_diff",
        "is_neutral",
        "is_friendly",
        "is_qualifier",
        "is_major_tournament",
    ]
    weights.write_text(
        "feature,train_mean,train_std,home_win,draw,away_win\n"
        + "".join(f"{name},0,1,0.1,0.0,-0.1\n" for name in feature_rows),
        encoding="utf-8",
    )
    metadata.write_text(json.dumps({"best_temperature": 0.8}), encoding="utf-8")
    current_elo.write_text("team,elo\nMexico,1512\n", encoding="utf-8")
    feature_store.write_text("match_date,home_team,away_team\n2026-06-10,Mexico,USA\n", encoding="utf-8")
    form.write_text("match_date,team\n2026-06-10,Mexico\n", encoding="utf-8")
    live.write_text("match_date,home_team,away_team\n2026-06-10,Mexico,USA\n", encoding="utf-8")
    calibration.write_text("{}", encoding="utf-8")
    ratings.write_text("team,rating\nMexico,75\n", encoding="utf-8")

    monkeypatch.setattr(artifacts, "CURRENT_ELO_PATH", current_elo)
    monkeypatch.setattr(artifacts, "FEATURE_STORE_PATH", feature_store)
    monkeypatch.setattr(artifacts, "FORM_PATH", form)
    monkeypatch.setattr(artifacts, "LIVE_RESULTS_PATH", live)
    monkeypatch.setattr(artifacts, "CALIBRATION_STATE_PATH", calibration)
    monkeypatch.setattr(artifacts, "RATINGS_PATH", ratings)
    monkeypatch.setattr(
        artifacts,
        "MODEL_FILES_BY_VERSION",
        {
            "v4_1_weighted_softmax_elo_form": {
                "model_name": "WeightedSoftmaxEloFormModel",
                "weights": weights,
                "metadata": metadata,
            }
        },
    )

    state_path = tmp_path / "runtime.json.gz"
    manifest_path = tmp_path / "manifest.json"
    first = artifacts.build_runtime_artifacts(
        matches_path=matches,
        dynamic_elo_path=elo,
        output_path=state_path,
        manifest_path=manifest_path,
    )
    first_state_bytes = state_path.read_bytes()
    second = artifacts.build_runtime_artifacts(
        matches_path=matches,
        dynamic_elo_path=elo,
        output_path=state_path,
        manifest_path=manifest_path,
    )

    payload = artifacts.read_runtime_payload(state_path)
    mexico = payload["teams"]["mexico"]["events"]

    assert first_state_bytes == state_path.read_bytes()
    assert first["content_version"] == second["content_version"]
    assert second["wrote_runtime_state"] is False
    assert second["wrote_runtime_manifest"] is False
    assert mexico[0]["elo_post"] == pytest.approx(1510.0)
    assert mexico[1]["opponent_elo"] == pytest.approx(1500.0)
    assert payload["live_feature_count"] == 1


def test_p3h_history_lookup_can_be_built_from_runtime_payload() -> None:
    payload = {
        "teams": {
            "mexico": {
                "team_name": "Mexico",
                "events": [
                    {
                        "date": "2026-06-01",
                        "goals_for": 2,
                        "goals_against": 1,
                        "total_goals": 3,
                        "is_draw": False,
                        "points": 3.0,
                    }
                ],
            }
        }
    }

    lookup = artifacts.build_p3h_history_lookup_from_payload(payload)

    assert list(lookup) == ["mexico"]
    assert float(lookup["mexico"].iloc[0]["points"]) == 3.0
