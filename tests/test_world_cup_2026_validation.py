import pandas as pd

from src.simulation.world_cup_2026_validation import (
    build_world_cup_2026_validation_report,
    validate_group_stage_integrity,
    validate_knockout_integrity,
    validate_phase_probabilities,
    validate_qualifiers_integrity,
    validate_sample_scenario_quality,
    validate_standings_integrity,
    validate_tournament_run_integrity,
)


def _valid_group_results() -> pd.DataFrame:
    records = []
    for group_index, group_letter in enumerate("ABCDEFGHIJKL", start=0):
        teams = [f"Team {group_index * 4 + seed:02d}" for seed in range(1, 5)]
        matchups = [
            (teams[0], teams[1]),
            (teams[0], teams[2]),
            (teams[0], teams[3]),
            (teams[1], teams[2]),
            (teams[1], teams[3]),
            (teams[2], teams[3]),
        ]
        for match_number, (team_a, team_b) in enumerate(matchups, start=1):
            records.append(
                {
                    "match_id": f"G{group_letter}_{match_number}",
                    "group_name": f"Group {group_letter}",
                    "team_a": team_a,
                    "team_b": team_b,
                    "team_a_goals": 1,
                    "team_b_goals": 0,
                    "result": "team_a_win",
                    "winner": team_a,
                    "points_team_a": 3,
                    "points_team_b": 0,
                }
            )
    return pd.DataFrame(records)


def _valid_standings() -> pd.DataFrame:
    records = []
    for group_letter in "ABCDEFGHIJKL":
        for rank in range(1, 5):
            goals_for = 8 - rank
            goals_against = rank
            records.append(
                {
                    "group_name": f"Group {group_letter}",
                    "team_name": f"Team {group_letter}{rank}",
                    "played": 3,
                    "wins": max(0, 4 - rank),
                    "draws": 0,
                    "losses": max(0, rank - 1),
                    "goals_for": goals_for,
                    "goals_against": goals_against,
                    "goal_difference": goals_for - goals_against,
                    "points": {1: 9, 2: 6, 3: 3, 4: 0}[rank],
                    "group_rank": rank,
                }
            )
    return pd.DataFrame(records)


def _valid_qualifiers() -> pd.DataFrame:
    standings = _valid_standings()
    top_two = standings[standings["group_rank"] <= 2].copy()
    top_two["qualification_type"] = "group_top_2"
    thirds = standings[standings["group_rank"] == 3].head(8).copy()
    thirds["qualification_type"] = "best_third"
    return pd.concat([top_two, thirds], ignore_index=True)


def _valid_knockout_results() -> pd.DataFrame:
    records = []
    round_counts = {
        "Round of 32": 16,
        "Round of 16": 8,
        "Quarter-finals": 4,
        "Semi-finals": 2,
        "Final": 1,
    }
    team_number = 1
    for round_name, count in round_counts.items():
        for match_number in range(1, count + 1):
            team_a = f"Team {team_number:02d}"
            team_b = f"Team {team_number + 1:02d}"
            records.append(
                {
                    "round_name": round_name,
                    "match_id": f"{round_name}_{match_number}",
                    "team_a": team_a,
                    "team_b": team_b,
                    "team_a_goals": 1,
                    "team_b_goals": 0,
                    "winner": team_a,
                    "decided_by": "regular_time",
                }
            )
            team_number += 2
    return pd.DataFrame(records)


def _valid_tournament_result() -> dict:
    return {
        "champion": "Team 01",
        "runner_up": "Team 02",
        "semifinalists": ["Team 01", "Team 02", "Team 03", "Team 04"],
        "quarterfinalists": [f"Team {i:02d}" for i in range(1, 9)],
        "round_of_16_teams": [f"Team {i:02d}" for i in range(1, 17)],
        "round_of_32_teams": [f"Team {i:02d}" for i in range(1, 33)],
        "group_results": _valid_group_results(),
        "group_standings": _valid_standings(),
        "qualifiers": _valid_qualifiers(),
        "knockout_results": _valid_knockout_results(),
    }


def test_validate_group_stage_integrity_detects_duplicate_matches() -> None:
    group_results = _valid_group_results()
    group_results.loc[1, "match_id"] = group_results.loc[0, "match_id"]

    validation = validate_group_stage_integrity(group_results)

    assert validation["is_valid"] is False
    assert validation["checks"]["duplicate_match_ids"] == 1


def test_validate_group_stage_integrity_passes_mock_structure() -> None:
    validation = validate_group_stage_integrity(_valid_group_results())

    assert validation["is_valid"] is True


def test_validate_standings_integrity_validates_played_equals_three() -> None:
    standings = _valid_standings()
    standings.loc[0, "played"] = 2

    validation = validate_standings_integrity(standings)

    assert validation["is_valid"] is False
    assert validation["checks"]["teams_with_bad_played"] == 1


def test_validate_qualifiers_integrity_requires_32_teams() -> None:
    validation = validate_qualifiers_integrity(_valid_qualifiers().head(31))

    assert validation["is_valid"] is False
    assert validation["checks"]["qualifier_count"] == 31


def test_validate_qualifiers_integrity_detects_duplicates() -> None:
    qualifiers = _valid_qualifiers()
    qualifiers.loc[1, "team_name"] = qualifiers.loc[0, "team_name"]

    validation = validate_qualifiers_integrity(qualifiers)

    assert validation["is_valid"] is False
    assert validation["checks"]["duplicate_teams"]


def test_validate_knockout_integrity_validates_round_sizes() -> None:
    validation = validate_knockout_integrity(_valid_knockout_results())

    assert validation["is_valid"] is True
    assert validation["checks"]["round_counts"]["Final"] == 1


def test_validate_tournament_run_integrity_detects_missing_keys() -> None:
    validation = validate_tournament_run_integrity({"champion": "Team 01"})

    assert validation["is_valid"] is False
    assert "runner_up" in validation["checks"]["missing_keys"]


def test_validate_phase_probabilities_detects_bad_champion_sum() -> None:
    summary = {
        "champion_probabilities": {"A": 0.4, "B": 0.4},
        "final_appearance_probabilities": {"A": 1.0, "B": 1.0},
        "semifinal_appearance_probabilities": {"A": 2.0, "B": 2.0},
        "quarterfinal_appearance_probabilities": {"A": 4.0, "B": 4.0},
        "round_of_16_probabilities": {"A": 8.0, "B": 8.0},
        "round_of_32_probabilities": {"A": 16.0, "B": 16.0},
    }

    validation = validate_phase_probabilities(summary)

    assert validation["is_valid"] is False


def test_validate_sample_scenario_quality_detects_duplicate_teams() -> None:
    teams = _valid_standings()[["group_name", "team_name"]].copy()
    teams["tournament_id"] = "T"
    teams["tournament_name"] = "Sample"
    teams.loc[1, "team_name"] = teams.loc[0, "team_name"]

    validation = validate_sample_scenario_quality(teams)

    assert validation["is_valid"] is False
    assert validation["checks"]["duplicate_teams"]


def test_build_world_cup_2026_validation_report_returns_overall_is_valid() -> None:
    teams = _valid_standings()[["group_name", "team_name"]].copy()
    teams["tournament_id"] = "T"
    teams["tournament_name"] = "Sample"
    summary = {
        "champion_probabilities": {"Team 01": 1.0},
        "final_appearance_probabilities": {"Team 01": 1.0, "Team 02": 1.0},
        "semifinal_appearance_probabilities": {
            "Team 01": 1.0,
            "Team 02": 1.0,
            "Team 03": 1.0,
            "Team 04": 1.0,
        },
        "quarterfinal_appearance_probabilities": {
            f"Team {i:02d}": 1.0 for i in range(1, 9)
        },
        "round_of_16_probabilities": {
            f"Team {i:02d}": 1.0 for i in range(1, 17)
        },
        "round_of_32_probabilities": {
            f"Team {i:02d}": 1.0 for i in range(1, 33)
        },
    }

    report = build_world_cup_2026_validation_report(
        teams,
        _valid_tournament_result(),
        summary_dict=summary,
    )

    assert "overall_is_valid" in report
    assert report["overall_is_valid"] is True
