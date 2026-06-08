from src.simulation.knockout_probabilities import (
    compute_knockout_advance_probabilities,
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
