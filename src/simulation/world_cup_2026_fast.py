"""Ultra-fast official WC2026 simulator using analytical probability cache."""

from __future__ import annotations

import time
from itertools import combinations
from typing import Any

import numpy as np
import pandas as pd

from src.fifa_ranking import normalize_team_name_for_fifa_merge
from src.paths import LIVE_DATA_DIR
from src.prediction_modes import (
    CANONICAL_TOURNAMENT_MODEL_VERSION,
    SimulationMode,
    TOURNAMENT_ENGINE_VERSION,
    prediction_mode_for_simulation,
    resolve_as_of,
    validate_tournament_mode,
)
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
LIVE_RESULTS_CANDIDATES = (
    LIVE_DATA_DIR / "live_worldcup_open_results.csv",
    LIVE_DATA_DIR / "live_matches.csv",
    LIVE_DATA_DIR / "live_worldcup_matchdays.csv",
)


def simulate_official_world_cup_once_fast(
    model_version: str = CANONICAL_TOURNAMENT_MODEL_VERSION,
    random_seed: int | None = 42,
    sampling_mode: str = "monte_carlo",
    calibration_mode: str = "fifa_strict",
    probability_cache: dict[str, Any] | None = None,
    groups: dict[str, list[dict[str, Any]]] | None = None,
    bracket_slots: list[dict[str, Any]] | None = None,
    max_goals: int = 10,
    simulation_mode: str = SimulationMode.PRE_TOURNAMENT_FROZEN.value,
    as_of: str | None = None,
    completed_results: dict[tuple[str, str], Any] | None = None,
) -> dict[str, Any]:
    """Simulate one official WC2026 tournament with fast cached probabilities."""
    if sampling_mode not in VALID_SAMPLING_MODES:
        raise ValueError(f"Invalid sampling_mode: {sampling_mode}.")
    if calibration_mode not in VALID_CALIBRATION_MODES:
        raise ValueError(f"Invalid calibration_mode: {calibration_mode}.")
    resolved_simulation_mode = validate_tournament_mode(simulation_mode)
    prediction_mode = prediction_mode_for_simulation(resolved_simulation_mode)
    effective_as_of = resolve_as_of(prediction_mode, as_of).isoformat()
    rng = np.random.default_rng(random_seed)
    groups = groups or _load_group_structure()
    bracket_slots = bracket_slots or _load_bracket_records()
    cache = probability_cache or _build_cache_for_groups(
        groups,
        model_version,
        max_goals,
        calibration_mode,
        prediction_mode=prediction_mode.value,
        as_of=effective_as_of,
    )
    effective_sampling_mode = _effective_sampling_mode(sampling_mode, calibration_mode)
    fixed_results = completed_results
    if fixed_results is None:
        fixed_results = (
            _load_completed_results(effective_as_of)
            if resolved_simulation_mode == SimulationMode.REMAINING_CONDITIONAL
            else {}
        )
    group_stage = _simulate_group_stage_fast(
        groups,
        cache,
        rng,
        effective_sampling_mode,
        completed_results=fixed_results,
    )
    bracket_result = _simulate_bracket_fast(
        group_stage["group_standings"],
        group_stage["third_place_table"],
        cache,
        rng,
        effective_sampling_mode,
        bracket_slots,
        completed_results=fixed_results,
    )
    scoreline_model_version = cache.get("scoreline_model_version") or cache["model"].model_version
    return {
        "model_version": model_version,
        "1x2_model_version": model_version if model_version in {"v4_trained_softmax_elo_form", "v4_1_weighted_softmax_elo_form"} else None,
        "scoreline_model_version": scoreline_model_version,
        "goal_model_version": scoreline_model_version if scoreline_model_version != cache["model"].model_version else None,
        "base_poisson_model_version": cache["model"].model_version,
        "tournament_engine_version": TOURNAMENT_ENGINE_VERSION,
        "simulation_mode": resolved_simulation_mode.value,
        "as_of": effective_as_of,
        "completed_matches": _completed_result_count(fixed_results),
        "completed_group_matches": _completed_group_result_count(fixed_results),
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
            "scoreline_model_version": scoreline_model_version,
            "tournament_engine_version": TOURNAMENT_ENGINE_VERSION,
            "sampling_mode": sampling_mode,
            "effective_sampling_mode": effective_sampling_mode,
            "calibration_mode": calibration_mode,
            "bracket_note": "Bracket approximation from local slot config; official complete fixture bracket is not hardcoded.",
        },
    }


def simulate_official_world_cup_monte_carlo_fast(
    n_tournaments: int = 10000,
    model_version: str = CANONICAL_TOURNAMENT_MODEL_VERSION,
    random_seed: int | None = 42,
    sampling_mode: str = "monte_carlo",
    calibration_mode: str = "fifa_strict",
    batch_size: int = 1000,
    max_goals: int = 10,
    simulation_mode: str = SimulationMode.PRE_TOURNAMENT_FROZEN.value,
    as_of: str | None = None,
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
    resolved_simulation_mode = validate_tournament_mode(simulation_mode)
    prediction_mode = prediction_mode_for_simulation(resolved_simulation_mode)
    effective_as_of = resolve_as_of(prediction_mode, as_of).isoformat()

    start = time.perf_counter()
    groups = _load_group_structure()
    bracket_slots = _load_bracket_records()
    cache = _build_cache_for_groups(
        groups,
        model_version,
        max_goals,
        calibration_mode,
        prediction_mode=prediction_mode.value,
        as_of=effective_as_of,
    )
    completed_results = (
        _load_completed_results(effective_as_of)
        if resolved_simulation_mode == SimulationMode.REMAINING_CONDITIONAL
        else {}
    )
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
                simulation_mode=resolved_simulation_mode.value,
                as_of=effective_as_of,
                completed_results=completed_results,
            )
            update_tournament_aggregators(aggregators, result)

    elapsed = time.perf_counter() - start
    summary = finalize_tournament_aggregators(aggregators, n_tournaments)
    scoreline_model_version = cache.get("scoreline_model_version") or cache["model"].model_version
    summary.update(
        {
            "n_tournaments": n_tournaments,
            "n_match_simulations": None,
            "model_version": model_version,
            "1x2_model_version": model_version if model_version in {"v4_trained_softmax_elo_form", "v4_1_weighted_softmax_elo_form"} else None,
            "scoreline_model_version": scoreline_model_version,
            "goal_model_version": scoreline_model_version if scoreline_model_version != cache["model"].model_version else None,
            "base_poisson_model_version": cache["model"].model_version,
            "tournament_engine_version": TOURNAMENT_ENGINE_VERSION,
            "simulation_mode": resolved_simulation_mode.value,
            "as_of": effective_as_of,
            "completed_matches": _completed_result_count(completed_results),
            "completed_group_matches": _completed_group_result_count(completed_results),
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
                "scoreline_model_version": scoreline_model_version,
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
    prediction_mode: str,
    as_of: str,
) -> dict[str, Any]:
    teams = [team["team_name"] for group in groups.values() for team in group]
    return build_match_probability_cache(
        teams,
        model_version=model_version,
        max_goals=max_goals,
        calibration_mode=calibration_mode,
        prediction_mode=prediction_mode,
        as_of=as_of,
    )


def _simulate_group_stage_fast(
    groups: dict[str, list[dict[str, Any]]],
    cache: dict[str, Any],
    rng: np.random.Generator,
    sampling_mode: str,
    completed_results: dict[tuple[str, str], Any] | None = None,
) -> dict[str, Any]:
    group_matches: list[dict[str, Any]] = []
    standings: list[dict[str, Any]] = []
    for group_name, teams in groups.items():
        stats = _initial_group_stats(group_name, teams, cache)
        for match_number, (team_a, team_b) in enumerate(combinations(teams, 2), start=1):
            package = get_match_package_from_cache(cache, team_a["team_name"], team_b["team_name"])
            fixed = _completed_result_for_pair(
                completed_results or {},
                package["team_a"],
                package["team_b"],
                stage="group",
            )
            outcome = (
                _fixed_outcome_from_result(package, fixed)
                if fixed is not None
                else sample_match_outcome_mode(package, rng, mode=sampling_mode)
            )
            outcome["fixed_real_result"] = fixed is not None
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
    completed_results: dict[tuple[str, str], Any] | None = None,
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
            fixed = _completed_result_for_pair(
                completed_results or {},
                package["team_a"],
                package["team_b"],
                stage="knockout",
            )
            outcome = (
                _fixed_outcome_from_result(package, fixed, knockout=True)
                if fixed is not None
                else sample_match_outcome_mode(package, rng, mode=sampling_mode, knockout=True)
            )
            outcome["fixed_real_result"] = fixed is not None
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
        "fixed_real_result": bool(outcome.get("fixed_real_result", False)),
        "result_source": outcome.get("result_source"),
    }


def _load_completed_results(as_of: str) -> dict[tuple[str, str], Any]:
    frames = [_read_completed_results_frame(path) for path in LIVE_RESULTS_CANDIDATES]
    frames = [frame for frame in frames if not frame.empty]
    if not frames:
        return {}
    frame = pd.concat(frames, ignore_index=True, sort=False)
    if "match_id" in frame.columns and frame["match_id"].notna().all():
        frame = frame.drop_duplicates(subset=["match_id"], keep="last")
    else:
        frame = frame.drop_duplicates(
            subset=["match_date", "home_team", "away_team", "home_score", "away_score"],
            keep="last",
        )
    required = {"match_date", "home_team", "away_team", "home_score", "away_score"}
    if frame.empty or not required.issubset(frame.columns):
        return {}
    frame["match_date_parsed"] = pd.to_datetime(frame["match_date"], errors="coerce")
    cutoff = pd.Timestamp(as_of)
    if cutoff.tzinfo is not None:
        cutoff = cutoff.tz_convert("UTC").tz_localize(None)
    frame = frame[
        frame["match_date_parsed"].notna()
        & (frame["match_date_parsed"] < cutoff)
        & frame["home_score"].notna()
        & frame["away_score"].notna()
    ]
    output: dict[tuple[str, str], Any] = {}
    for row in frame.to_dict("records"):
        home_key = normalize_team_name_for_fifa_merge(row["home_team"]) or str(row["home_team"])
        away_key = normalize_team_name_for_fifa_merge(row["away_team"]) or str(row["away_team"])
        output.setdefault(tuple(sorted((home_key, away_key))), []).append(row)
    return output


def _read_completed_results_frame(path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        frame = pd.read_csv(path, low_memory=False)
    except Exception:
        return pd.DataFrame()
    rename_map = {
        "team_a": "home_team",
        "team_b": "away_team",
        "team_a_goals": "home_score",
        "team_b_goals": "away_score",
    }
    frame = frame.rename(columns={key: value for key, value in rename_map.items() if key in frame.columns})
    required = ["match_date", "home_team", "away_team", "home_score", "away_score"]
    if not set(required).issubset(frame.columns):
        return pd.DataFrame()
    keep = [
        column
        for column in [
            "match_id",
            "match_date",
            "home_team",
            "away_team",
            "home_score",
            "away_score",
            "phase",
            "group_name",
            "source",
        ]
        if column in frame.columns
    ]
    return frame[keep].copy()


def _completed_result_for_pair(
    completed: dict[tuple[str, str], Any],
    team_a: str,
    team_b: str,
    *,
    stage: str | None = None,
) -> dict[str, Any] | None:
    a_key = normalize_team_name_for_fifa_merge(team_a) or team_a
    b_key = normalize_team_name_for_fifa_merge(team_b) or team_b
    value = completed.get(tuple(sorted((a_key, b_key))))
    if value is None:
        return None
    candidates = value if isinstance(value, list) else [value]
    if stage == "knockout":
        candidates = [row for row in candidates if not _is_group_result(row)]
    elif stage == "group":
        candidates = [
            row
            for row in candidates
            if _is_group_result(row) or not str(row.get("phase") or "").strip()
        ]
    if not candidates:
        return None
    row = candidates[-1]
    home_key = normalize_team_name_for_fifa_merge(row.get("home_team")) or str(row.get("home_team"))
    if a_key == home_key:
        goals_a, goals_b = int(row["home_score"]), int(row["away_score"])
    else:
        goals_a, goals_b = int(row["away_score"]), int(row["home_score"])
    return {**row, "team_a_goals": goals_a, "team_b_goals": goals_b}


def _is_group_result(row: dict[str, Any]) -> bool:
    row_group = row.get("group_name")
    phase = str(row.get("phase") or "").casefold()
    return bool(pd.notna(row_group) and str(row_group).strip()) or any(
        token in phase for token in ("group", "grupo")
    )


def _completed_result_count(completed: dict[tuple[str, str], Any]) -> int:
    return sum(len(value) if isinstance(value, list) else 1 for value in completed.values())


def _completed_group_result_count(completed: dict[tuple[str, str], Any]) -> int:
    return sum(
        1
        for value in completed.values()
        for row in (value if isinstance(value, list) else [value])
        if _is_group_result(row)
    )


def _fixed_outcome_from_result(
    package: dict[str, Any],
    result: dict[str, Any],
    *,
    knockout: bool = False,
) -> dict[str, Any]:
    goals_a = int(result["team_a_goals"])
    goals_b = int(result["team_b_goals"])
    if goals_a > goals_b:
        winner, loser, result_type = package["team_a"], package["team_b"], "team_a_win"
    elif goals_b > goals_a:
        winner, loser, result_type = package["team_b"], package["team_a"], "team_b_win"
    else:
        winner, loser, result_type = _fixed_knockout_winner(package, result, knockout)
    return {
        "team_a": package["team_a"],
        "team_b": package["team_b"],
        "team_a_goals": goals_a,
        "team_b_goals": goals_b,
        "winner": winner,
        "loser": loser,
        "result_type": result_type,
        "decided_by": "regular_time",
        "sampling_mode": "fixed_real_result",
        "upset_label": "Resultado real fijado",
        "team_a_win_probability": package["team_a_win_probability"],
        "draw_probability": package["draw_probability"],
        "team_b_win_probability": package["team_b_win_probability"],
        "expected_goals_team_a": package["expected_goals_team_a"],
        "expected_goals_team_b": package["expected_goals_team_b"],
        "result_source": result.get("source") or "live_worldcup_open_results",
    }


def _fixed_knockout_winner(
    package: dict[str, Any],
    result: dict[str, Any],
    knockout: bool,
) -> tuple[str | None, str | None, str]:
    if not knockout:
        return None, None, "draw"
    winner_name = normalize_team_name_for_fifa_merge(result.get("winner"))
    team_a_key = normalize_team_name_for_fifa_merge(package["team_a"])
    team_b_key = normalize_team_name_for_fifa_merge(package["team_b"])
    if winner_name == team_a_key:
        return package["team_a"], package["team_b"], "team_a_win"
    if winner_name == team_b_key:
        return package["team_b"], package["team_a"], "team_b_win"
    home_penalties = pd.to_numeric(result.get("home_penalty_score"), errors="coerce")
    away_penalties = pd.to_numeric(result.get("away_penalty_score"), errors="coerce")
    if pd.notna(home_penalties) and pd.notna(away_penalties) and home_penalties != away_penalties:
        home_key = normalize_team_name_for_fifa_merge(result.get("home_team"))
        home_won = home_penalties > away_penalties
        package_a_won = home_won if team_a_key == home_key else not home_won
        if package_a_won:
            return package["team_a"], package["team_b"], "team_a_win"
        return package["team_b"], package["team_a"], "team_b_win"
    raise ValueError(
        "A completed knockout match is tied but has no winner or penalty score; "
        "refusing to re-simulate a completed result."
    )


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
