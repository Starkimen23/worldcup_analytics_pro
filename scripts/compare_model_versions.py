"""Compare Poisson baseline_v1 against fifa_weighted_v2 for key matchups."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.services.model_service import get_poisson_model  # noqa: E402


MATCHUPS = [
    ("Brazil", "Germany"),
    ("Argentina", "France"),
    ("Mexico", "United States"),
    ("Spain", "Portugal"),
    ("England", "Netherlands"),
    ("France", "Spain"),
    ("Brazil", "France"),
    ("France", "Brazil"),
    ("Portugal", "Brazil"),
]


def compare_matchup(team_a: str, team_b: str) -> dict[str, Any]:
    """Compare one matchup across supported Poisson model versions."""
    baseline = get_poisson_model("baseline_v1").predict(team_a, team_b)
    fifa_weighted = get_poisson_model("fifa_weighted_v2").predict(team_a, team_b)
    return {
        "team_a": team_a,
        "team_b": team_b,
        "baseline_v1": baseline,
        "fifa_weighted_v2": fifa_weighted,
        "team_a_win_probability_diff": round(
            fifa_weighted["prob_team_a_win"] - baseline["prob_team_a_win"],
            4,
        ),
        "expected_goals_team_a_diff": round(
            fifa_weighted["expected_goals_team_a"] - baseline["expected_goals_team_a"],
            4,
        ),
        "expected_goals_team_b_diff": round(
            fifa_weighted["expected_goals_team_b"] - baseline["expected_goals_team_b"],
            4,
        ),
        "baseline_rating_diff": round(
            baseline["rating_value_team_a"] - baseline["rating_value_team_b"],
            4,
        ),
        "fifa_weighted_rating_diff": round(
            fifa_weighted["rating_value_team_a"] - fifa_weighted["rating_value_team_b"],
            4,
        ),
    }


def compare_model_versions(matchups: list[tuple[str, str]] | None = None) -> list[dict[str, Any]]:
    """Compare all default matchups and return JSON-friendly records."""
    return [compare_matchup(team_a, team_b) for team_a, team_b in (matchups or MATCHUPS)]


def _print_comparison(record: dict[str, Any]) -> None:
    team_a = record["team_a"]
    team_b = record["team_b"]
    baseline = record["baseline_v1"]
    fifa_weighted = record["fifa_weighted_v2"]
    print(f"\n{team_a} vs {team_b}")
    print("baseline_v1:")
    print(
        "  "
        f"xG {team_a}: {baseline['expected_goals_team_a']}, "
        f"xG {team_b}: {baseline['expected_goals_team_b']}, "
        f"P({team_a} win): {baseline['prob_team_a_win']}, "
        f"Draw: {baseline['prob_draw']}, "
        f"P({team_b} win): {baseline['prob_team_b_win']}, "
        f"rating: {baseline['rating_column_used']}, "
        f"rating values: {baseline['rating_value_team_a']} - {baseline['rating_value_team_b']}, "
        f"rating diff: {record['baseline_rating_diff']}"
    )
    baseline_params = baseline.get("model_parameters", {})
    print(
        "  "
        f"params: attack={baseline_params.get('attack_weight')}, "
        f"defense={baseline_params.get('defense_weight')}, "
        f"rating_weight={baseline_params.get('rating_weight')}, "
        f"rating_clip={baseline_params.get('min_rating_adjustment')}-"
        f"{baseline_params.get('max_rating_adjustment')}"
    )
    print("fifa_weighted_v2:")
    print(
        "  "
        f"xG {team_a}: {fifa_weighted['expected_goals_team_a']}, "
        f"xG {team_b}: {fifa_weighted['expected_goals_team_b']}, "
        f"P({team_a} win): {fifa_weighted['prob_team_a_win']}, "
        f"Draw: {fifa_weighted['prob_draw']}, "
        f"P({team_b} win): {fifa_weighted['prob_team_b_win']}, "
        f"rating: {fifa_weighted['rating_column_used']}, "
        f"rating values: {fifa_weighted['rating_value_team_a']} - "
        f"{fifa_weighted['rating_value_team_b']}, "
        f"rating diff: {record['fifa_weighted_rating_diff']}"
    )
    fifa_params = fifa_weighted.get("model_parameters", {})
    print(
        "  "
        f"params: attack={fifa_params.get('attack_weight')}, "
        f"defense={fifa_params.get('defense_weight')}, "
        f"rating_weight={fifa_params.get('rating_weight')}, "
        f"rating_clip={fifa_params.get('min_rating_adjustment')}-"
        f"{fifa_params.get('max_rating_adjustment')}"
    )
    print(
        "diff v2-v1: "
        f"P({team_a} win) {record['team_a_win_probability_diff']}, "
        f"xG {team_a} {record['expected_goals_team_a_diff']}, "
        f"xG {team_b} {record['expected_goals_team_b_diff']}"
    )


def main() -> int:
    print("Poisson model version comparison")
    print("baseline_v1 vs fifa_weighted_v2")
    for record in compare_model_versions():
        _print_comparison(record)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
