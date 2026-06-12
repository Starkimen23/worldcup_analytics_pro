from src.simulation.knockout_probabilities import (
    compute_knockout_advance_probabilities,
    extra_time_penalty_prior,
    label_knockout_result_surprise,
)


def test_knockout_advance_probabilities_sum_to_one() -> None:
    result = compute_knockout_advance_probabilities(
        "France",
        "DR Congo",
        {
            "team_a_win_probability": 0.68,
            "draw_probability": 0.18,
            "team_b_win_probability": 0.14,
        },
        rating_a=92,
        rating_b=45,
        competitive_gap={"dominance_label": "Favorito elite", "favorite_side": "team_a"},
    )

    total = result["team_a_advance_probability"] + result["team_b_advance_probability"]

    assert abs(total - 1.0) < 0.001
    assert result["team_a_advance_probability"] > result["team_a_regular_win_probability"]
    assert result["team_a_advance_probability"] > result["team_b_advance_probability"]
    assert result["advancement_probability_type"] == "knockout_qualification"
    assert result["conditional_tiebreak_model"] == "elo_prior_extra_time_penalties"


def test_knockout_surprise_label_for_underdog_advancing() -> None:
    label = label_knockout_result_surprise(
        "DR Congo",
        "France",
        "DR Congo",
        {
            "team_a_advance_probability": 0.88,
            "team_b_advance_probability": 0.12,
        },
    )

    assert label == "Alta sorpresa"


def test_extra_time_penalty_prior_is_conservative() -> None:
    strong_favorite = extra_time_penalty_prior(92, 45)
    underdog = extra_time_penalty_prior(45, 92)
    even = extra_time_penalty_prior(70, 70)

    assert 0.52 <= strong_favorite <= 0.55
    assert 0.45 <= underdog <= 0.48
    assert even == 0.5
