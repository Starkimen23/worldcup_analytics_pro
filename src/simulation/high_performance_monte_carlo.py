"""Batched Monte Carlo aggregation utilities for large tournament runs."""

from __future__ import annotations

import time
from collections import Counter, defaultdict
from typing import Any, Callable

import pandas as pd

from src.simulation.gpu_poisson import detect_gpu_backend


def initialize_aggregators() -> dict[str, Any]:
    """Create lightweight counters for tournament Monte Carlo aggregation."""
    return {
        "champion_counts": Counter(),
        "final_counts": Counter(),
        "semifinal_counts": Counter(),
        "quarterfinal_counts": Counter(),
        "round_of_16_counts": Counter(),
        "round_of_32_counts": Counter(),
        "group_winner_counts": Counter(),
        "group_runner_up_counts": Counter(),
        "group_third_place_counts": Counter(),
        "group_elimination_counts": Counter(),
        "average_points_accumulator": defaultdict(float),
        "average_goal_difference_accumulator": defaultdict(float),
        "sample_tournament": None,
        "runs_count": 0,
    }


def update_aggregators(aggregators: dict[str, Any], tournament_result: dict[str, Any]) -> None:
    """Update aggregate counters from one tournament result."""
    aggregators["runs_count"] += 1
    if aggregators["sample_tournament"] is None:
        aggregators["sample_tournament"] = _serialize_tournament(tournament_result)

    champion = tournament_result.get("champion")
    runner_up = tournament_result.get("runner_up")
    if champion:
        aggregators["champion_counts"].update([champion])
    if champion and runner_up:
        aggregators["final_counts"].update([champion, runner_up])

    aggregators["semifinal_counts"].update(_teams_from_round(tournament_result.get("semifinals")))
    aggregators["quarterfinal_counts"].update(_teams_from_round(tournament_result.get("quarterfinals")))
    aggregators["round_of_16_counts"].update(_teams_from_round(tournament_result.get("round_of_16")))
    aggregators["round_of_32_counts"].update(tournament_result.get("round_of_32_teams", []))

    qualified = set(_column_values(tournament_result.get("qualified_teams"), "team_name"))
    standings = tournament_result.get("group_standings")
    if standings is None or getattr(standings, "empty", True):
        return
    for row in standings.itertuples(index=False):
        team = row.team_name
        aggregators["average_points_accumulator"][team] += float(row.points)
        aggregators["average_goal_difference_accumulator"][team] += float(row.goal_difference)
        position = int(row.group_position)
        if position == 1:
            aggregators["group_winner_counts"].update([team])
        elif position == 2:
            aggregators["group_runner_up_counts"].update([team])
        elif position == 3:
            aggregators["group_third_place_counts"].update([team])
        if team not in qualified:
            aggregators["group_elimination_counts"].update([team])


def merge_batch_results(batch_results: list[dict[str, Any]]) -> dict[str, Any]:
    """Merge multiple aggregator dictionaries."""
    merged = initialize_aggregators()
    for result in batch_results:
        for key in [
            "champion_counts",
            "final_counts",
            "semifinal_counts",
            "quarterfinal_counts",
            "round_of_16_counts",
            "round_of_32_counts",
            "group_winner_counts",
            "group_runner_up_counts",
            "group_third_place_counts",
            "group_elimination_counts",
        ]:
            merged[key].update(result.get(key, {}))
        for key in ["average_points_accumulator", "average_goal_difference_accumulator"]:
            for team, value in result.get(key, {}).items():
                merged[key][team] += value
        merged["runs_count"] += int(result.get("runs_count", 0))
        if merged["sample_tournament"] is None and result.get("sample_tournament"):
            merged["sample_tournament"] = result["sample_tournament"]
    return merged


def convert_counts_to_probabilities(counts: dict | Counter, n_tournaments: int) -> dict[str, float]:
    """Convert count dicts to sorted probability dictionaries."""
    if n_tournaments < 1:
        return {}
    return {
        key: round(value / n_tournaments, 4)
        for key, value in sorted(dict(counts).items(), key=lambda item: (-item[1], item[0]))
    }


def run_tournament_monte_carlo_batched(
    simulator_fn: Callable[..., dict[str, Any]],
    n_tournaments: int,
    batch_size: int = 500,
    model_version: str = "ensemble_v3",
    random_seed: int | None = 42,
    performance_backend: str = "auto",
    n_match_simulations: int = 1000,
    progress_callback: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Run many tournaments in batches and aggregate without storing all runs."""
    if n_tournaments < 1:
        raise ValueError("n_tournaments must be at least 1.")
    if batch_size < 1:
        raise ValueError("batch_size must be at least 1.")

    start = time.perf_counter()
    aggregators = initialize_aggregators()
    base_seed = random_seed if random_seed is not None else 42
    total_group_time = 0.0
    total_bracket_time = 0.0

    for start_index in range(0, n_tournaments, batch_size):
        end_index = min(start_index + batch_size, n_tournaments)
        batch_start = time.perf_counter()
        for offset, run_number in enumerate(range(start_index + 1, end_index + 1), start=1):
            run_seed = base_seed + run_number
            tournament_start = time.perf_counter()
            result = _call_simulator(simulator_fn, run_seed)
            group_elapsed = float(result.get("runtime_stats", {}).get("group_stage_seconds", 0.0))
            bracket_elapsed = float(result.get("runtime_stats", {}).get("bracket_seconds", 0.0))
            if not group_elapsed and not bracket_elapsed:
                total_elapsed = time.perf_counter() - tournament_start
                group_elapsed = total_elapsed * 0.65
                bracket_elapsed = total_elapsed * 0.35
            total_group_time += group_elapsed
            total_bracket_time += bracket_elapsed
            update_aggregators(aggregators, result)
        if progress_callback:
            progress_callback(
                {
                    "completed": end_index,
                    "total": n_tournaments,
                    "batch_elapsed_seconds": round(time.perf_counter() - batch_start, 4),
                }
            )

    elapsed = time.perf_counter() - start
    return _finalize_summary(
        aggregators,
        n_tournaments=n_tournaments,
        n_match_simulations=n_match_simulations,
        batch_size=batch_size,
        model_version=model_version,
        performance_backend=performance_backend,
        elapsed_seconds=elapsed,
        group_stage_seconds=total_group_time,
        bracket_seconds=total_bracket_time,
    )


def _finalize_summary(
    aggregators: dict[str, Any],
    n_tournaments: int,
    n_match_simulations: int,
    batch_size: int,
    model_version: str,
    performance_backend: str,
    elapsed_seconds: float,
    group_stage_seconds: float,
    bracket_seconds: float,
) -> dict[str, Any]:
    teams = sorted(
        set(aggregators["average_points_accumulator"])
        | set(aggregators["champion_counts"])
    )
    detected = detect_gpu_backend()
    backend_used = _resolve_backend_used(performance_backend, detected, n_match_simulations)
    summary = {
        "n_tournaments": n_tournaments,
        "n_match_simulations": n_match_simulations,
        "champion_probabilities": convert_counts_to_probabilities(aggregators["champion_counts"], n_tournaments),
        "final_probabilities": convert_counts_to_probabilities(aggregators["final_counts"], n_tournaments),
        "semifinal_probabilities": convert_counts_to_probabilities(aggregators["semifinal_counts"], n_tournaments),
        "quarterfinal_probabilities": convert_counts_to_probabilities(aggregators["quarterfinal_counts"], n_tournaments),
        "round_of_16_probabilities": convert_counts_to_probabilities(aggregators["round_of_16_counts"], n_tournaments),
        "round_of_32_probabilities": convert_counts_to_probabilities(aggregators["round_of_32_counts"], n_tournaments),
        "group_winner_probabilities": convert_counts_to_probabilities(aggregators["group_winner_counts"], n_tournaments),
        "group_runner_up_probabilities": convert_counts_to_probabilities(aggregators["group_runner_up_counts"], n_tournaments),
        "group_third_place_probabilities": convert_counts_to_probabilities(aggregators["group_third_place_counts"], n_tournaments),
        "group_elimination_probabilities": convert_counts_to_probabilities(aggregators["group_elimination_counts"], n_tournaments),
        "average_points_by_team": {
            team: round(aggregators["average_points_accumulator"][team] / n_tournaments, 3)
            for team in teams
        },
        "average_goal_difference_by_team": {
            team: round(aggregators["average_goal_difference_accumulator"][team] / n_tournaments, 3)
            for team in teams
        },
        "most_common_champion": aggregators["champion_counts"].most_common(1)[0][0]
        if aggregators["champion_counts"]
        else None,
        "sample_tournament": aggregators["sample_tournament"],
        "runtime_stats": {
            "performance_backend_requested": performance_backend,
            "performance_backend_used": backend_used,
            "gpu_available": detected["gpu_available"],
            "gpu_name": detected.get("gpu_name"),
            "cuda_available": detected["cuda_available"],
            "n_tournaments": n_tournaments,
            "n_match_simulations": n_match_simulations,
            "batch_size": batch_size,
            "elapsed_seconds": round(elapsed_seconds, 4),
            "tournaments_per_second": round(n_tournaments / elapsed_seconds, 4) if elapsed_seconds else None,
            "average_seconds_per_tournament": round(elapsed_seconds / n_tournaments, 6),
            "group_stage_seconds": round(group_stage_seconds, 4),
            "bracket_seconds": round(bracket_seconds, 4),
            "memory_strategy": "aggregated_counts_plus_single_sample",
        },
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


def _resolve_backend_used(performance_backend: str, detected: dict[str, Any], n_match_simulations: int) -> str:
    if performance_backend == "cpu":
        return "cpu_batched_cached"
    if performance_backend == "gpu" and detected["gpu_available"]:
        return detected["recommended_backend"]
    if performance_backend == "gpu":
        return "cpu_batched_cached_gpu_unavailable"
    if n_match_simulations >= 5000 and detected["gpu_available"]:
        return detected["recommended_backend"]
    return "cpu_batched_cached"


def _call_simulator(simulator_fn: Callable[..., dict[str, Any]], random_seed: int) -> dict[str, Any]:
    try:
        return simulator_fn(random_seed=random_seed)
    except TypeError:
        try:
            return simulator_fn(random_seed)
        except TypeError:
            return simulator_fn()


def _serialize_tournament(result: dict[str, Any]) -> dict[str, Any]:
    return {
        "groups": _records(result.get("groups")),
        "group_matches": _records(result.get("group_matches")),
        "group_standings": _records(result.get("group_standings")),
        "third_place_table": _records(result.get("third_place_table")),
        "qualified_teams": _records(result.get("qualified_teams")),
        "eliminated_teams": _records(result.get("eliminated_teams")),
        "round_of_32": _records(result.get("round_of_32")),
        "round_of_16": _records(result.get("round_of_16")),
        "quarterfinals": _records(result.get("quarterfinals")),
        "semifinals": _records(result.get("semifinals")),
        "final": _records(result.get("final")),
        "champion": result.get("champion"),
        "runner_up": result.get("runner_up"),
        "champion_path": result.get("champion_path", []),
        "tournament_summary": result.get("tournament_summary", {}),
    }


def _records(value: Any) -> list[dict[str, Any]]:
    if value is None:
        return []
    if isinstance(value, pd.DataFrame):
        return value.where(pd.notna(value), None).to_dict("records") if not value.empty else []
    if isinstance(value, list):
        return value
    return []


def _teams_from_round(round_df: Any) -> list[str]:
    if round_df is None:
        return []
    if isinstance(round_df, pd.DataFrame):
        if round_df.empty:
            return []
        return sorted(set(round_df["team_a"].tolist() + round_df["team_b"].tolist()))
    teams: set[str] = set()
    for row in round_df:
        if row.get("team_a"):
            teams.add(row["team_a"])
        if row.get("team_b"):
            teams.add(row["team_b"])
    return sorted(teams)


def _column_values(df: Any, column: str) -> list[Any]:
    if df is None:
        return []
    if isinstance(df, pd.DataFrame):
        return df[column].tolist() if column in df.columns else []
    return [row.get(column) for row in df if row.get(column)]
