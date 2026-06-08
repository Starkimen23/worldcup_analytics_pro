import pandas as pd

from src.simulation.tournament import GenericTournamentSimulator


class MockMatchSimulator:
    def simulate_match(self, team_a: str, team_b: str) -> pd.DataFrame:
        team_a_goals = 2 if team_a < team_b else 1
        team_b_goals = 1 if team_a < team_b else 2
        result = "team_a_win" if team_a_goals > team_b_goals else "team_b_win"
        return pd.DataFrame(
            {
                "simulation_id": [1, 2],
                "team_a": [team_a, team_a],
                "team_b": [team_b, team_b],
                "team_a_goals": [team_a_goals, team_a_goals],
                "team_b_goals": [team_b_goals, team_b_goals],
                "total_goals": [team_a_goals + team_b_goals] * 2,
                "result": [result, result],
                "scoreline": [f"{team_a_goals}-{team_b_goals}"] * 2,
                "team_a_win": [result == "team_a_win"] * 2,
                "draw": [False, False],
                "team_b_win": [result == "team_b_win"] * 2,
                "both_teams_score": [True, True],
                "over_1_5": [True, True],
                "over_2_5": [True, True],
                "over_3_5": [False, False],
                "under_2_5": [False, False],
            }
        )


class DrawMatchSimulator:
    def simulate_match(self, team_a: str, team_b: str) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "simulation_id": [1],
                "team_a": [team_a],
                "team_b": [team_b],
                "team_a_goals": [1],
                "team_b_goals": [1],
                "total_goals": [2],
                "result": ["draw"],
                "scoreline": ["1-1"],
                "team_a_win": [False],
                "draw": [True],
                "team_b_win": [False],
                "both_teams_score": [True],
                "over_1_5": [True],
                "over_2_5": [False],
                "over_3_5": [False],
                "under_2_5": [True],
            }
        )


def _sample_teams() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "tournament_id": ["T"] * 8,
            "tournament_name": ["Sample"] * 8,
            "group_name": ["Group A"] * 4 + ["Group B"] * 4,
            "team_name": [
                "Brazil",
                "Germany",
                "Mexico",
                "United States",
                "Argentina",
                "France",
                "Spain",
                "Portugal",
            ],
            "seed": [1, 2, 3, 4, 1, 2, 3, 4],
        }
    )


def test_validate_tournament_teams_detects_missing_columns() -> None:
    simulator = GenericTournamentSimulator(MockMatchSimulator())
    validation = simulator.validate_tournament_teams(
        pd.DataFrame({"team_name": ["Brazil"]})
    )

    assert validation["is_valid"] is False
    assert "tournament_id" in validation["missing_columns"]
    assert "group_name" in validation["missing_columns"]


def test_generate_group_fixtures_generates_12_matches_for_two_groups_of_four() -> None:
    simulator = GenericTournamentSimulator(MockMatchSimulator())

    fixtures = simulator.generate_group_fixtures(_sample_teams())

    assert len(fixtures) == 12
    assert set(fixtures["stage_name"]) == {"Group Stage"}


def test_build_group_standings_calculates_points() -> None:
    simulator = GenericTournamentSimulator(MockMatchSimulator())
    results = pd.DataFrame(
        {
            "match_id": ["M1", "M2"],
            "group_name": ["Group A", "Group A"],
            "team_a": ["Brazil", "Brazil"],
            "team_b": ["Germany", "Mexico"],
            "team_a_goals": [2, 1],
            "team_b_goals": [0, 1],
            "result": ["team_a_win", "draw"],
            "winner": ["Brazil", None],
            "points_team_a": [3, 1],
            "points_team_b": [0, 1],
        }
    )

    standings = simulator.build_group_standings(results)
    brazil = standings[standings["team_name"] == "Brazil"].iloc[0]

    assert brazil["points"] == 4
    assert brazil["played"] == 2


def test_select_group_qualifiers_takes_top_two_per_group() -> None:
    simulator = GenericTournamentSimulator(MockMatchSimulator())
    standings = pd.DataFrame(
        {
            "group_name": ["Group A"] * 3 + ["Group B"] * 3,
            "team_name": ["A1", "A2", "A3", "B1", "B2", "B3"],
            "played": [2] * 6,
            "wins": [2, 1, 0, 2, 1, 0],
            "draws": [0] * 6,
            "losses": [0, 1, 2, 0, 1, 2],
            "goals_for": [5, 3, 1, 5, 3, 1],
            "goals_against": [1, 2, 5, 1, 2, 5],
            "goal_difference": [4, 1, -4, 4, 1, -4],
            "points": [6, 3, 0, 6, 3, 0],
        }
    )

    qualifiers = simulator.select_group_qualifiers(standings)

    assert len(qualifiers) == 4
    assert set(qualifiers["group_rank"]) == {1, 2}


def test_simulate_knockout_match_always_returns_winner() -> None:
    simulator = GenericTournamentSimulator(DrawMatchSimulator(), random_seed=7)

    result = simulator.simulate_knockout_match("Brazil", "Germany")

    assert result["winner"] in {"Brazil", "Germany"}
    assert result["decided_by"] == "penalties"


def test_simulate_tournament_once_returns_champion() -> None:
    simulator = GenericTournamentSimulator(MockMatchSimulator(), random_seed=42)

    result = simulator.simulate_tournament_once(_sample_teams())

    assert result["champion"]
    assert "group_standings" in result
    assert "knockout_results" in result


def test_simulate_tournament_many_returns_requested_runs() -> None:
    simulator = GenericTournamentSimulator(MockMatchSimulator(), random_seed=42)

    runs, summary = simulator.simulate_tournament_many(_sample_teams(), n_tournaments=5)

    assert len(runs) == 5
    assert summary["n_tournaments"] == 5


def test_simulate_tournament_many_summary_includes_champion_probabilities() -> None:
    simulator = GenericTournamentSimulator(MockMatchSimulator(), random_seed=42)

    _, summary = simulator.simulate_tournament_many(_sample_teams(), n_tournaments=3)

    assert "champion_probabilities" in summary
    assert summary["champion_probabilities"]
