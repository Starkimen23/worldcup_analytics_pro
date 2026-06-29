from scripts.reports.audit_p2f_poisson_consistency import consistency_issue, p2f_decision, scoreline_result


def test_p2f_decision_uses_close_draw_threshold() -> None:
    assert p2f_decision(0.37, 0.33, 0.30, 25.0) == "draw"
    assert p2f_decision(0.37, 0.32, 0.31, 25.0) == "home_win"


def test_scoreline_result_maps_score_to_1x2_class() -> None:
    assert scoreline_result("1-0") == "home_win"
    assert scoreline_result("1-1") == "draw"
    assert scoreline_result("0-2") == "away_win"


def test_consistency_issue_flags_p2f_draw_with_non_draw_top_score() -> None:
    issue = consistency_issue(
        {
            "p2f_decision": "draw",
            "top_scoreline_result": "home_win",
            "poisson_bucket_decision": "home_win",
        }
    )

    assert issue == "p2f_draw_top_score_non_draw"


def test_consistency_issue_flags_non_draw_with_poisson_draw_bucket() -> None:
    issue = consistency_issue(
        {
            "p2f_decision": "home_win",
            "top_scoreline_result": "draw",
            "poisson_bucket_decision": "draw",
        }
    )

    assert issue == "p2f_non_draw_poisson_bucket_draw"
