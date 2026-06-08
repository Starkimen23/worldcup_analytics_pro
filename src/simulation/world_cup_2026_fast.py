"""Ultra-fast official WC2026 simulator using analytical probability cache."""

from __future__ import annotations

import time
from itertools import combinations
from typing import Any

import numpy as np
import pandas as pd

from src.simulation.fast_match_sampler import VALID_SAMPLING_MODES, sample_match_outcome_mode
from src.simulation.fifa_dominance_calibration import VALID_CALIBRATION_MODES
from src.simulation.poisson_probability_cache import (
    build_match_probability_cache,
    get_match_package_from_cache,
    resolve_team_name_from_cache,
)
from src.simulation.tournament_aggregators import (
    finalize_tournament_aggregators,
    initialize_tournament_aggregators,
    update_tournament_aggregators,
)
from src.simulation.wc2026_bracket import load_bracket_slots
from src.wc2026_official_data import apply_team_aliases, load_official_groups

ROUND_ORDER = ["Round of 32", "Round of 16", "Quarter-finals", "Semi-finals", "Final"]
ROUND_KEYS = {
    "Round of 32": "round_of_32",
    "Round of 16": "round_of_16",
    "Quarter-finals": "quarterfinals",
    "Semi-finals": "semifinals",
    "Final": "final",
}


def simulate_official_world_cup_once_fast(
    model_version: str = "ensemble_v3",
    random_seed: int | None = 42,
    sampling_mode: str = "monte_carlo",
    calibration_mode: str = "fifa_strict",
    probability_cache: dict[str, Any] | None = None,
    groups: dict[str, list[dict[str, Any]]] | None = None,
    bracket_slots: list[dict[str, Any]] | None = None,
    max_goals: int = 10,
) -> dict[str, Any]:
    """Simulate one official WC2026 tournament with fast cached probabilities."""
    if sampling_mode not in VALID_SAMPLING_MODES:
        raise ValueError(f"Invalid sampling_mode: {sampling_mode}.")
    if calibration_mode not in VALID_CALIBRATION_MODES:
        raise ValueError(f"Invalid calibration_mode: {calibration_mode}.")
    rng = np.random.default_rng(random_seed)
    groups = groups or _load_group_structure()
    bracket_slots = bracket_slots or _load_bracket_records()
    cache = probability_cache or _build_cache_for_groups(groups, model_version, max_goals, calibration_mode)
    effective_sampling_mode = _effective_sampling_mode(sampling_mode, calibration_mode)
    group_stage = _simulate_group_stage_fast(groups, cache, rng, effective_sampling_mode)
    bracket_result = _simulate_bracket_fast(
        group_stage["group_standings"],
        group_stage["third_place_table"],
        cache,
        rng,
        effective_sampling_mode,
        bracket_slots,
    )
    return {
        "model_version": cache["model"].model_version,
        "rating_column_used": cache["model"].rating_column or "ranking_score",
        "sampling_mode": sampling_mode,
        "effective_sampling_mode": effective_sampling_mode,
        "calibration_mode": calibration_mode,
        "groups": _groups_to_records(groups),
        "group_matches": group_stage["group_matches"],
        "group_results": group_stage["group_matches"],
        "group_standings": group_stage["group_standings"],
        "third_place_table": group_stage["third_place_table"],
        "third_place_ranking": group_stage["third_place_table"],
        "qualified_teams": group_stage["qualified_teams"],
        "eliminated_teams": group_stage["eliminated_teams"],
        "round_of_32": bracket_result["round_of_32"],
        "round_of_16": bracket_result["round_of_16"],
        "quarterfinals": bracket_result["quarterfinals"],
        "semifinals": bracket_result["semifinals"],
        "final": bracket_result["final"],
        "champion": bracket_result["champion"],
        "runner_up": bracket_result["runner_up"],
        "champion_path": bracket_result["champion_path"],
        "round_of_32_teams": [row["team_name"] for row in group_stage["qualified_teams"]],
        "round_of_16_teams": [match["winner"] for match in bracket_result["round_of_32"]],
        "quarterfinalists": _teams_from_matches(bracket_result["quarterfinals"]),
        "semifinalists": _teams_from_matches(bracket_result["semifinals"]),
        "finalists": _teams_from_matches(bracket_result["final"]),
        "tournament_summary": {
            "champion": bracket_result["champion"],
            "runner_up": bracket_result["runner_up"],
            "model_version": model_version,
            "sampling_mode": sampling_mode,
            "effective_sampling_mode": effective_sampling_mode,
            "calibration_mode": calibration_mode,
            "bracket_note": "Bracket approximation from local slot config; official complete fixture bracket is not hardcoded.",
        },
    }


def simulate_official_world_cup_monte_carlo_fast(
    n_tournaments: int = 10000,
    model_version: str = "ensemble_v3",
    random_seed: int | None = 42,
    sampling_mode: str = "monte_carlo",
    calibration_mode: str = "fifa_strict",
    batch_size: int = 1000,
    max_goals: int = 10,
) -> dict[str, Any]:
    """Run fast official WC2026 Monte Carlo with a single probability cache."""
    if n_tournaments < 1:
        raise ValueError("n_tournaments must be at least 1.")
    if batch_size < 1:
        raise ValueError("batch_size must be at least 1.")
    if sampling_mode not in VALID_SAMPLING_MODES:
        raise ValueError(f"Invalid sampling_mode: {sampling_mode}.")
    if calibration_mode not in VALID_CALIBRATION_MODES:
        raise ValueError(f"Invalid calibration_mode: {calibration_mode}.")

    start = time.perf_counter()
    groups = _load_group_structure()
    bracket_slots = _load_bracket_records()
    cache = _build_cache_for_groups(groups, model_version, max_goals, calibration_mode)
    effective_sampling_mode = _effective_sampling_mode(sampling_mode, calibration_mode)
    aggregators = initialize_tournament_aggregators()
    base_seed = random_seed if random_seed is not None else 42
    for batch_start in range(0, n_tournaments, batch_size):
        batch_end = min(batch_start + batch_size, n_tournaments)
        for run_number in range(batch_start + 1, batch_end + 1):
            result = simulate_official_world_cup_once_fast(
                model_version=model_version,
                random_seed=base_seed + run_number,
                sampling_mode=sampling_mode,
                calibration_mode=calibration_mode,
                probability_cache=cache,
                groups=groups,
                bracket_slots=bracket_slots,
                max_goals=max_goals,
            )
            update_tournament_aggregators(aggregators, result)

    elapsed = time.perf_counter() - start
    summary = finalize_tournament_aggregators(aggregators, n_tournaments)
    summary.update(
        {
            "n_tournaments": n_tournaments,
            "n_match_simulations": None,
            "model_version": model_version,
            "sampling_mode": sampling_mode,
            "effective_sampling_mode": effective_sampling_mode,
            "calibration_mode": calibration_mode,
            "bracket_note": "Bracket approximation from local slot config; official complete fixture bracket is not hardcoded.",
            "disclaimer": "Simulacion probabilistica con motor fast analitico; no garantiza resultados deportivos.",
            "runtime_stats": {
                "engine": "fast_vectorized_probability_cache",
                "elapsed_seconds": round(elapsed, 4),
                "tournaments_per_second": round(n_tournaments / elapsed, 4) if elapsed else None,
                "n_tournaments": n_tournaments,
                "batch_size": batch_size,
                "sampling_mode": sampling_mode,
                "effective_sampling_mode": effective_sampling_mode,
                "calibration_mode": calibration_mode,
                "model_version": model_version,
                "cache_size": len(cache["packages"]),
                "max_goals": max_goals,
                "n_match_simulations_note": "n_match_simulations not used by fast analytical engine",
                "memory_strategy": "aggregated_counts_plus_single_sample",
            },
        }
    )
    return summary


def _load_group_structure() -> dict[str, list[dict[str, Any]]]:
    groups_df = apply_team_aliases(load_official_groups(), "team_name")
    groups: dict[str, list[dict[str, Any]]] = {}
    for row in groups_df.sort_values(["group_name", "seed"]).to_dict("records"):
        groups.setdefault(row["group_name"], []).append(
            {
                "group_name": row["group_name"],
                "team_name": row["canonical_team_name"],
                "original_team_name": row["original_team_name"],
                "seed": int(row["seed"]),
            }
        )
    return groups


def _load_bracket_records() -> list[dict[str, Any]]:
    return load_bracket_slots().sort_values("display_order").to_dict("records")


def _build_cache_for_groups(
    groups: dict[str, list[dict[str, Any]]],
    model_version: str,
    max_goals: int,
    calibration_mode: str,
) -> dict[str, Any]:
    teams = [team["team_name"] for group in groups.values() for team in group]
    return build_match_probability_cache(
        teams,
        model_version=model_version,
        max_goals=max_goals,
        calibration_mode=calibration_mode,
    )


def _simulate_group_stage_fast(
    groups: dict[str, list[dict[str, Any]]],
    cache: dict[str, Any],
    rng: np.random.Generator,
    sampling_mode: str,
) -> dict[str, Any]:
    group_matches: list[dict[str, Any]] = []
    standings: list[dict[str, Any]] = []
    for group_name, teams in groups.items():
        stats = _initial_group_stats(group_name, teams, cache)
        for match_number, (team_a, team_b) in enumerate(combinations(teams, 2), start=1):
            package = get_match_package_from_cache(cache, team_a["team_name"], team_b["team_name"])
            outcome = sample_match_outcome_mode(package, rng, mode=sampling_mode)
            _apply_group_result(stats, outcome)
            group_matches.append(
                {
                    "group_name": group_name,
                    "match_number_in_group": match_number,
                    "team_a": outcome["team_a"],
                    "team_b": outcome["team_b"],
                    "team_a_original_name": team_a["original_team_name"],
                    "team_b_original_name": team_b["original_team_name"],
                    **_public_match_fields(outcome),
                }
            )
        group_rows = _rank_group_rows(list(stats.values()))
        standings.extend(group_rows)

    third_place_table = _rank_thirds(standings)
    qualified_thirds = {row["team_name"] for row in third_place_table if row["qualified_as_third_place"]}
    for row in standings:
        if row["group_position"] <= 2:
            row["qualification_status"] = "qualified_direct"
        elif row["team_name"] in qualified_thirds:
            row["qualification_status"] = "qualified_best_third"
        else:
            row["qualification_status"] = "eliminated"
    qualified = [row for row in standings if row["qualification_status"] in {"qualified_direct", "qualified_best_third"}]
    eliminated = [row for row in standings if row["qualification_status"] == "eliminated"]
    return {
        "group_matches": group_matches,
        "group_standings": standings,
        "third_place_table": third_place_table,
        "qualified_teams": qualified,
        "eliminated_teams": eliminated,
    }


def _simulate_bracket_fast(
    group_standings: list[dict[str, Any]],
    third_place_table: list[dict[str, Any]],
    cache: dict[str, Any],
    rng: np.random.Generator,
    sampling_mode: str,
    bracket_slots: list[dict[str, Any]],
) -> dict[str, Any]:
    slot_lookup = _build_slot_lookup(group_standings, third_place_table)
    winners: dict[str, str] = {}
    output: dict[str, list[dict[str, Any]]] = {key: [] for key in ROUND_KEYS.values()}
    for round_name in ROUND_ORDER:
        for row in [record for record in bracket_slots if record["round"] == round_name]:
            team_a = _resolve_slot(row["slot_a"], slot_lookup, winners)
            team_b = _resolve_slot(row["slot_b"], slot_lookup, winners)
            if not team_a or not team_b:
                continue
            package = get_match_package_from_cache(cache, team_a, team_b)
            outcome = sample_match_outcome_mode(package, rng, mode=sampling_mode, knockout=True)
            match = {
                "round": round_name,
                "round_name": round_name,
                "match_id": row["match_id"],
                "slot_a": row["slot_a"],
                "slot_b": row["slot_b"],
                "team_a": outcome["team_a"],
                "team_b": outcome["team_b"],
                **_public_match_fields(outcome),
            }
            winners[row["match_id"]] = outcome["winner"]
            output[ROUND_KEYS[round_name]].append(match)
    final = output["final"]
    champion = final[-1]["winner"] if final else None
    runner_up = final[-1]["loser"] if final else None
    champion_path = [
        match
        for matches in output.values()
        for match in matches
        if match.get("winner") == champion
    ]
    return {
        **output,
        "champion": champion,
        "runner_up": runner_up,
        "champion_path": champion_path,
    }


def _initial_group_stats(
    group_name: str,
    teams: list[dict[str, Any]],
    cache: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    stats = {}
    for team in teams:
        model_team_name = resolve_team_name_from_cache(cache, team["team_name"])
        strength = cache.get("team_strengths", {}).get(team["team_name"], {})
        if not strength:
            strength = cache.get("team_strengths", {}).get(model_team_name, {})
        stats[model_team_name] = {
            "group_name": group_name,
            "team_name": model_team_name,
            "played": 0,
            "wins": 0,
            "draws": 0,
            "losses": 0,
            "goals_for": 0,
            "goals_against": 0,
            "goal_difference": 0,
            "points": 0,
            "model_score": float(strength.get("rating_value") or 50.0),
        }
    return stats


def _apply_group_result(stats: dict[str, dict[str, Any]], outcome: dict[str, Any]) -> None:
    team_a = stats[outcome["team_a"]]
    team_b = stats[outcome["team_b"]]
    goals_a = int(outcome["team_a_goals"])
    goals_b = int(outcome["team_b_goals"])
    _update_team_stats(team_a, goals_a, goals_b)
    _update_team_stats(team_b, goals_b, goals_a)
    if goals_a > goals_b:
        team_a["wins"] += 1
        team_a["points"] += 3
        team_b["losses"] += 1
    elif goals_b > goals_a:
        team_b["wins"] += 1
        team_b["points"] += 3
        team_a["losses"] += 1
    else:
        team_a["draws"] += 1
        team_b["draws"] += 1
        team_a["points"] += 1
        team_b["points"] += 1


def _update_team_stats(row: dict[str, Any], goals_for: int, goals_against: int) -> None:
    row["played"] += 1
    row["goals_for"] += goals_for
    row["goals_against"] += goals_against
    row["goal_difference"] = row["goals_for"] - row["goals_against"]


def _rank_group_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ranked = sorted(
        rows,
        key=lambda row: (
            -row["points"],
            -row["goal_difference"],
            -row["goals_for"],
            -row["model_score"],
            row["team_name"],
        ),
    )
    for index, row in enumerate(ranked, start=1):
        row["group_position"] = index
        row["group_rank"] = index
        row["qualification_status"] = "third_pending" if index == 3 else ("qualified_direct" if index <= 2 else "eliminated")
    return ranked


def _rank_thirds(standings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    thirds = [dict(row) for row in standings if int(row["group_position"]) == 3]
    thirds = sorted(
        thirds,
        key=lambda row: (
            -row["points"],
            -row["goal_difference"],
            -row["goals_for"],
            -row["model_score"],
            row["team_name"],
        ),
    )
    for index, row in enumerate(thirds, start=1):
        row["third_place_rank"] = index
        row["qualified_as_third_place"] = index <= 8
        row["qualification_status"] = "qualified_best_third" if index <= 8 else "eliminated"
    return thirds


def _build_slot_lookup(
    standings: list[dict[str, Any]],
    thirds: list[dict[str, Any]],
) -> dict[str, str]:
    lookup: dict[str, str] = {}
    for row in standings:
        group_letter = row["group_name"].replace("Group ", "")
        if row["group_position"] in {1, 2}:
            lookup[f"{row['group_position']}{group_letter}"] = row["team_name"]
    for row in thirds:
        group_letter = row["group_name"].replace("Group ", "")
        lookup[f"3{group_letter}"] = row["team_name"]
        lookup[f"3BEST{row['third_place_rank']}"] = row["team_name"]
    return lookup


def _resolve_slot(slot: Any, slot_lookup: dict[str, str], winners: dict[str, str]) -> str | None:
    text = str(slot)
    if text.startswith("W_"):
        return winners.get(text.replace("W_", ""))
    return slot_lookup.get(text)


def _public_match_fields(outcome: dict[str, Any]) -> dict[str, Any]:
    return {
        "team_a_goals": outcome["team_a_goals"],
        "team_b_goals": outcome["team_b_goals"],
        "winner": outcome["winner"],
        "loser": outcome.get("loser"),
        "result_type": outcome["result_type"],
        "decided_by": outcome["decided_by"],
        "sampling_mode": outcome["sampling_mode"],
        "upset_label": outcome["upset_label"],
        "team_a_win_probability": outcome["team_a_win_probability"],
        "draw_probability": outcome["draw_probability"],
        "team_b_win_probability": outcome["team_b_win_probability"],
        "expected_goals_team_a": outcome["expected_goals_team_a"],
        "expected_goals_team_b": outcome["expected_goals_team_b"],
        "team_a_regular_win_probability": outcome.get("team_a_regular_win_probability"),
        "team_b_regular_win_probability": outcome.get("team_b_regular_win_probability"),
        "team_a_advance_probability": outcome.get("team_a_advance_probability"),
        "team_b_advance_probability": outcome.get("team_b_advance_probability"),
        "dominance_label": outcome.get("dominance_label"),
        "favorite": outcome.get("favorite"),
    }


def _groups_to_records(groups: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    return [team for group in groups.values() for team in group]


def _teams_from_matches(matches: list[dict[str, Any]]) -> list[str]:
    teams: set[str] = set()
    for match in matches:
        teams.add(match["team_a"])
        teams.add(match["team_b"])
    return sorted(teams)


def _effective_sampling_mode(sampling_mode: str, calibration_mode: str) -> str:
    return "favorite" if calibration_mode == "favorite_path" else sampling_mode
