from scripts.diagnose_team_rating import diagnose_team_rating


def test_spain_v3_rating_reflects_top_fifa_calibration() -> None:
    diagnosis = diagnose_team_rating("Spain")

    assert diagnosis["team_name_found"] == "Spain"
    assert diagnosis["fifa_rank"] <= 5
    assert diagnosis["model_score_v3"] >= 90
    assert diagnosis["ranking_position"] <= 5
    assert diagnosis["warnings"] == []
