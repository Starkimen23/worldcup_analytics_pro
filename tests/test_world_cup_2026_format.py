import pandas as pd

from src.simulation.world_cup_2026 import WorldCup2026Simulator


class MockMatchSimulator:
    def simulate_match(self, team_a: str, team_b: str) -> pd.DataFrame:
        team_a_goals = 2 if team_a < team_b else 1
        team_b_goals = 1 if team_a < team_b else 2
        result = "team_a_win" if team_a_goals > team_b_goals else "team_b_win"
        return pd.DataFrame(
            {
                "simulation_id": [1],
                "team_a": [team_a],
                "team_b": [team_b],
                "team_a_goals": [team_a_goals],
                "team_b_goals": [team_b_goals],
                "total_goals": [team_a_goals + team_b_goals],
                "result": [result],
                "scoreline": [f"{team_a_goals}-{team_b_goals}"],
                "team_a_win": [result == "team_a_win"],
                "draw": [False],
                "team_b_win": [result == "team_b_win"],
                "both_teams_score": [True],
                "over_1_5": [True],
                "over_2_5": [True],
                "over_3_5": [False],
                "under_2_5": [False],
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


def _sample_48_teams() -> pd.DataFrame:
    records = []
    groups = [f"Group {letter}" for letter in "ABCDEFGHIJKL"]
    team_number = 1
    for group_name in groups:
        for seed in range(1, 5):
            records.append(
                {
                    "tournament_id": "T",
                    "tournament_name": "Sample",
                    "group_name": group_name,
                    "team_name": f"Team {team_number:02d}",
                    "seed": seed,
                }
            )
            team_number += 1

    return pd.DataFrame(records)


def test_validate_48_team_format_accepts_valid_shape() -> None:
    simulator = WorldCup2026Simulator(MockMatchSimulator())

    validation = simulator.validate_48_team_format(_sample_48_teams())

    assert validation["is_valid"] is True
    assert validation["team_count"] == 48
    assert validation["group_count"] == 12
    assert set(validation["teams_per_group"].values()) == {4}


def test_validate_48_team_format_rejects_invalid_shape() -> None:
    simulator = WorldCup2026Simulator(MockMatchSimulator())

    validation = simulator.validate_48_team_format(_sample_48_teams().head(47))

    assert validation["is_valid"] is False


def test_generate_group_stage_fixtures_generates_72_matches() -> None:
    simulator = WorldCup2026Simulator(MockMatchSimulator())

    fixtures = simulator.generate_group_stage_fixtures(_sample_48_teams())

    assert len(fixtures) == 72
    assert set(fixtures["stage_name"]) == {"Group Stage"}


def test_build_group_standings_calculates_points() -> None:
    simulator = WorldCup2026Simulator(MockMatchSimulator())
    results = pd.DataFrame(
        {
            "match_id": ["M1", "M2"],
            "group_name": ["Group A", "Group A"],
            "team_a": ["Team 01", "Team 01"],
            "team_b": ["Team 02", "Team 03"],
            "team_a_goals": [2, 1],
            "team_b_goals": [0, 1],
            "result": ["team_a_win", "draw"],
            "winner": ["Team 01", None],
            "points_team_a": [3, 1],
            "points_team_b": [0, 1],
        }
    )

    standings = simulator.build_group_standings(results)
    team = standings[standings["team_name"] == "Team 01"].iloc[0]

    assert team["points"] == 4
    assert team["group_rank"] == 1


def test_rank_third_placed_teams_generates_12_thirds() -> None:
    simulator = WorldCup2026Simulator(MockMatchSimulator())
    _, standings = simulator.simulate_group_stage(_sample_48_teams())

    thirds = simulator.rank_third_placed_teams(standings)

    assert len(thirds) == 12
    assert set(thirds["group_rank"]) == {3}


def test_select_round_of_32_qualifiers_generates_32_teams() -> None:
    simulator = WorldCup2026Simulator(MockMatchSimulator())
    _, standings = simulator.simulate_group_stage(_sample_48_teams())

    qualifiers = simulator.select_round_of_32_qualifiers(standings)

    assert len(qualifiers) == 32
    assert qualifiers["qualification_type"].value_counts()["group_top_2"] == 24
    assert qualifiers["qualification_type"].value_counts()["best_third"] == 8


def test_build_round_of_32_pairings_generates_16_matches() -> None:
    simulator = WorldCup2026Simulator(MockMatchSimulator())
    _, standings = simulator.simulate_group_stage(_sample_48_teams())
    qualifiers = simulator.select_round_of_32_qualifiers(standings)

    pairings = simulator.build_round_of_32_pairings(qualifiers)

    assert len(pairings) == 16
    assert set(pairings["round_name"]) == {"Round of 32"}


def test_simulate_knockout_round_returns_winners_for_draws() -> None:
    simulator = WorldCup2026Simulator(DrawMatchSimulator(), random_seed=42)
    pairings = pd.DataFrame(
        {
            "round_name": ["Round of 32"],
            "match_id": ["R32_01"],
            "team_a": ["Team 01"],
            "team_b": ["Team 02"],
        }
    )

    results, winners = simulator.simulate_knockout_round(pairings, "Round of 32")

    assert len(winners) == 1
    assert winners[0] in {"Team 01", "Team 02"}
    assert results.iloc[0]["decided_by"] == "penalties"


def test_simulate_tournament_once_returns_champion() -> None:
    simulator = WorldCup2026Simulator(MockMatchSimulator(), random_seed=42)

    result = simulator.simulate_tournament_once(_sample_48_teams())

    assert result["champion"]
    assert len(result["round_of_32_teams"]) == 32
    assert len(result["knockout_results"]) == 31


def test_simulate_tournament_many_summary_includes_champion_probabilities() -> None:
    simulator = WorldCup2026Simulator(MockMatchSimulator(), random_seed=42)

    runs, summary = simulator.simulate_tournament_many(
        _sample_48_teams(),
        n_tournaments=3,
    )

    assert len(runs) == 3
    assert "champion_probabilities" in summary
    assert summary["champion_probabilities"]
