from src.simulation.tournament_aggregators import (
    finalize_tournament_aggregators,
    initialize_tournament_aggregators,
    update_tournament_aggregators,
)


def _sample_tournament(champion: str = "France") -> dict:
    runner_up = "Spain" if champion == "France" else "France"
    return {
        "champion": champion,
        "runner_up": runner_up,
        "semifinalists": ["France", "Spain", "Brazil", "Argentina"],
        "quarterfinalists": ["France", "Spain", "Brazil", "Argentina", "England", "Portugal", "Germany", "Netherlands"],
        "round_of_16_teams": ["France", "Spain", "Brazil", "Argentina"],
        "round_of_32_teams": ["France", "Spain", "Brazil", "Argentina"],
        "group_matches": [],
        "third_place_table": [],
        "champion_path": [],
        "group_standings": [
            {
                "team_name": "France",
                "group_position": 1,
                "qualification_status": "qualified_direct",
                "points": 9,
                "goal_difference": 5,
            },
            {
                "team_name": "Spain",
                "group_position": 2,
                "qualification_status": "qualified_direct",
                "points": 6,
                "goal_difference": 2,
            },
            {
                "team_name": "Brazil",
                "group_position": 3,
                "qualification_status": "qualified_best_third",
                "points": 4,
                "goal_difference": 1,
            },
            {
                "team_name": "Argentina",
                "group_position": 4,
                "qualification_status": "eliminated",
                "points": 1,
                "goal_difference": -4,
            },
        ],
    }


def test_tournament_aggregators_finalize_probabilities() -> None:
    aggregators = initialize_tournament_aggregators()

    update_tournament_aggregators(aggregators, _sample_tournament("France"))
    update_tournament_aggregators(aggregators, _sample_tournament("Spain"))
    summary = finalize_tournament_aggregators(aggregators, n_tournaments=2)

    assert summary["champion_probabilities"]["France"] == 0.5
    assert summary["champion_probabilities"]["Spain"] == 0.5
    assert summary["group_winner_probabilities"]["France"] == 1.0
    assert summary["group_elimination_probabilities"]["Argentina"] == 1.0
    assert summary["average_points_by_team"]["France"] == 9.0
    assert summary["sample_tournament"]["champion"] == "France"


def test_tournament_aggregators_do_not_require_all_tournaments_in_memory() -> None:
    aggregators = initialize_tournament_aggregators()

    update_tournament_aggregators(aggregators, _sample_tournament("France"))

    assert aggregators["runs_count"] == 1
    assert aggregators["sample_tournament"]["champion"] == "France"
    assert "all_tournaments" not in aggregators
