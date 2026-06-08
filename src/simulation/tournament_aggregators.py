"""Incremental tournament aggregation for fast WC2026 simulations."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any


def initialize_tournament_aggregators() -> dict[str, Any]:
    """Initialize counters without storing every tournament."""
    return {
        "champion_counts": Counter(),
        "runner_up_counts": Counter(),
        "final_counts": Counter(),
        "semifinal_counts": Counter(),
        "quarterfinal_counts": Counter(),
        "round_of_16_counts": Counter(),
        "round_of_32_counts": Counter(),
        "group_winner_counts": Counter(),
        "group_runner_up_counts": Counter(),
        "group_third_place_counts": Counter(),
        "group_elimination_counts": Counter(),
        "points_accumulator": defaultdict(float),
        "goal_difference_accumulator": defaultdict(float),
        "sample_tournament": None,
        "runs_count": 0,
    }


def update_tournament_aggregators(
    aggregators: dict[str, Any],
    tournament_result: dict[str, Any],
) -> None:
    """Update counters from one fast tournament result."""
    aggregators["runs_count"] += 1
    if aggregators["sample_tournament"] is None:
        aggregators["sample_tournament"] = tournament_result

    champion = tournament_result.get("champion")
    runner_up = tournament_result.get("runner_up")
    if champion:
        aggregators["champion_counts"].update([champion])
    if runner_up:
        aggregators["runner_up_counts"].update([runner_up])
    aggregators["final_counts"].update(_clean([champion, runner_up]))
    aggregators["semifinal_counts"].update(tournament_result.get("semifinalists", []))
    aggregators["quarterfinal_counts"].update(tournament_result.get("quarterfinalists", []))
    aggregators["round_of_16_counts"].update(tournament_result.get("round_of_16_teams", []))
    aggregators["round_of_32_counts"].update(tournament_result.get("round_of_32_teams", []))

    for row in tournament_result.get("group_standings", []):
        team = row["team_name"]
        aggregators["points_accumulator"][team] += float(row["points"])
        aggregators["goal_difference_accumulator"][team] += float(row["goal_difference"])
        position = int(row["group_position"])
        status = row.get("qualification_status")
        if position == 1:
            aggregators["group_winner_counts"].update([team])
        elif position == 2:
            aggregators["group_runner_up_counts"].update([team])
        elif position == 3:
            aggregators["group_third_place_counts"].update([team])
        if status == "eliminated":
            aggregators["group_elimination_counts"].update([team])


def finalize_tournament_aggregators(
    aggregators: dict[str, Any],
    n_tournaments: int,
) -> dict[str, Any]:
    """Convert counters and accumulators into probability outputs."""
    teams = sorted(
        set(aggregators["points_accumulator"])
        | set(aggregators["champion_counts"])
    )
    summary = {
        "champion_probabilities": _probabilities(aggregators["champion_counts"], n_tournaments),
        "final_probabilities": _probabilities(aggregators["final_counts"], n_tournaments),
        "semifinal_probabilities": _probabilities(aggregators["semifinal_counts"], n_tournaments),
        "quarterfinal_probabilities": _probabilities(aggregators["quarterfinal_counts"], n_tournaments),
        "round_of_16_probabilities": _probabilities(aggregators["round_of_16_counts"], n_tournaments),
        "round_of_32_probabilities": _probabilities(aggregators["round_of_32_counts"], n_tournaments),
        "group_winner_probabilities": _probabilities(aggregators["group_winner_counts"], n_tournaments),
        "group_runner_up_probabilities": _probabilities(aggregators["group_runner_up_counts"], n_tournaments),
        "group_third_place_probabilities": _probabilities(aggregators["group_third_place_counts"], n_tournaments),
        "group_elimination_probabilities": _probabilities(aggregators["group_elimination_counts"], n_tournaments),
        "average_points_by_team": {
            team: round(aggregators["points_accumulator"][team] / n_tournaments, 3)
            for team in teams
        },
        "average_goal_difference_by_team": {
            team: round(aggregators["goal_difference_accumulator"][team] / n_tournaments, 3)
            for team in teams
        },
        "most_common_champion": aggregators["champion_counts"].most_common(1)[0][0]
        if aggregators["champion_counts"]
        else None,
        "sample_tournament": aggregators["sample_tournament"],
    }
    sample = aggregators["sample_tournament"]
    if sample:
        summary["latest_group_results"] = sample.get("group_matches", [])
        summary["latest_group_standings"] = sample.get("group_standings", [])
        summary["latest_third_place_ranking"] = sample.get("third_place_table", [])
        summary["latest_knockout_results"] = (
            sample.get("round_of_32", [])
            + sample.get("round_of_16", [])
            + sample.get("quarterfinals", [])
            + sample.get("semifinals", [])
            + sample.get("final", [])
        )
        summary["latest_champion_path"] = sample.get("champion_path", [])
    return summary


def _probabilities(counter: Counter, denominator: int) -> dict[str, float]:
    if denominator <= 0:
        return {}
    return {
        key: round(value / denominator, 4)
        for key, value in sorted(counter.items(), key=lambda item: (-item[1], item[0]))
    }


def _clean(values: list[Any]) -> list[Any]:
    return [value for value in values if value]
