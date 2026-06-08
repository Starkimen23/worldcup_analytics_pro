"""Validation and scenario quality checks for the World Cup 2026 format engine."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pandas as pd

EXPECTED_GROUP_MATCHES = 72
EXPECTED_STANDINGS_ROWS = 48
EXPECTED_GROUPS = 12
EXPECTED_TEAMS_PER_GROUP = 4
EXPECTED_QUALIFIERS = 32
EXPECTED_TOP_TWO_QUALIFIERS = 24
EXPECTED_BEST_THIRD_QUALIFIERS = 8

KNOCKOUT_ROUND_COUNTS = {
    "Round of 32": 16,
    "Round of 16": 8,
    "Quarter-finals": 4,
    "Semi-finals": 2,
    "Final": 1,
}

REQUIRED_TOURNAMENT_RESULT_KEYS = [
    "champion",
    "runner_up",
    "semifinalists",
    "quarterfinalists",
    "round_of_16_teams",
    "round_of_32_teams",
    "group_results",
    "group_standings",
    "qualifiers",
    "knockout_results",
]

EXPECTED_RUNS_COLUMNS = [
    "run_id",
    "champion",
    "runner_up",
    "semifinalists",
    "quarterfinalists",
    "round_of_16_teams",
    "round_of_32_teams",
]

PHASE_PROBABILITY_KEYS = [
    "champion_probabilities",
    "final_appearance_probabilities",
    "semifinal_appearance_probabilities",
    "quarterfinal_appearance_probabilities",
    "round_of_16_probabilities",
    "round_of_32_probabilities",
]


def validate_group_stage_integrity(group_results_df: pd.DataFrame) -> dict:
    """Validate the structural integrity of simulated group-stage results."""
    errors: list[str] = []
    warnings: list[str] = []
    checks: dict[str, Any] = {}
    required_columns = [
        "match_id",
        "group_name",
        "team_a",
        "team_b",
        "team_a_goals",
        "team_b_goals",
        "result",
    ]
    missing_columns = _missing_columns(group_results_df, required_columns)
    checks["missing_columns"] = missing_columns
    if missing_columns:
        errors.append(f"Missing group result columns: {', '.join(missing_columns)}")
        return _validation_result(checks, warnings, errors)

    checks["match_count"] = int(len(group_results_df))
    if len(group_results_df) != EXPECTED_GROUP_MATCHES:
        errors.append(
            f"Expected {EXPECTED_GROUP_MATCHES} group matches, found {len(group_results_df)}."
        )

    duplicate_match_ids = int(group_results_df["match_id"].duplicated().sum())
    checks["duplicate_match_ids"] = duplicate_match_ids
    if duplicate_match_ids:
        errors.append(f"Found {duplicate_match_ids} duplicated match_id values.")

    self_matches = int((group_results_df["team_a"] == group_results_df["team_b"]).sum())
    checks["self_matches"] = self_matches
    if self_matches:
        errors.append("Found group-stage matches where team_a equals team_b.")

    matches_per_group = _int_dict(group_results_df.groupby("group_name").size())
    checks["matches_per_group"] = matches_per_group
    bad_group_counts = {
        group: count for group, count in matches_per_group.items() if count != 6
    }
    if bad_group_counts:
        errors.append(f"Each group should have 6 matches; mismatches: {bad_group_counts}.")

    team_appearances = _team_appearance_counts(group_results_df)
    checks["team_match_counts"] = team_appearances
    bad_team_counts = {
        team: count for team, count in team_appearances.items() if count != 3
    }
    if bad_team_counts:
        errors.append(f"Each team should play 3 group matches; mismatches: {bad_team_counts}.")

    null_goal_rows = int(
        group_results_df[["team_a_goals", "team_b_goals"]].isna().any(axis=1).sum()
    )
    checks["matches_with_null_goals"] = null_goal_rows
    if null_goal_rows:
        errors.append(f"Found {null_goal_rows} group matches with null goals.")

    null_result_rows = int(group_results_df["result"].isna().sum())
    checks["matches_with_null_result"] = null_result_rows
    if null_result_rows:
        errors.append(f"Found {null_result_rows} group matches with null result.")

    return _validation_result(checks, warnings, errors)


def validate_standings_integrity(standings_df: pd.DataFrame) -> dict:
    """Validate standings shape and arithmetic consistency."""
    errors: list[str] = []
    warnings: list[str] = []
    checks: dict[str, Any] = {}
    required_columns = [
        "group_name",
        "team_name",
        "played",
        "goals_for",
        "goals_against",
        "goal_difference",
        "points",
    ]
    missing_columns = _missing_columns(standings_df, required_columns)
    checks["missing_columns"] = missing_columns
    if missing_columns:
        errors.append(f"Missing standings columns: {', '.join(missing_columns)}")
        return _validation_result(checks, warnings, errors)

    checks["row_count"] = int(len(standings_df))
    if len(standings_df) != EXPECTED_STANDINGS_ROWS:
        errors.append(
            f"Expected {EXPECTED_STANDINGS_ROWS} standings rows, found {len(standings_df)}."
        )

    group_count = int(standings_df["group_name"].nunique())
    checks["group_count"] = group_count
    if group_count != EXPECTED_GROUPS:
        errors.append(f"Expected {EXPECTED_GROUPS} groups, found {group_count}.")

    teams_per_group = _int_dict(standings_df.groupby("group_name")["team_name"].count())
    checks["teams_per_group"] = teams_per_group
    bad_group_sizes = {
        group: count
        for group, count in teams_per_group.items()
        if count != EXPECTED_TEAMS_PER_GROUP
    }
    if bad_group_sizes:
        errors.append(f"Each group should have 4 teams; mismatches: {bad_group_sizes}.")

    bad_played = standings_df[pd.to_numeric(standings_df["played"], errors="coerce") != 3]
    checks["teams_with_bad_played"] = int(len(bad_played))
    if not bad_played.empty:
        errors.append("Every team should have played exactly 3 group matches.")

    points = pd.to_numeric(standings_df["points"], errors="coerce")
    bad_points = standings_df[points.isna() | (points < 0) | (points > 9)]
    checks["teams_with_bad_points"] = int(len(bad_points))
    if not bad_points.empty:
        errors.append("Group-stage points must be between 0 and 9.")

    expected_goal_difference = (
        pd.to_numeric(standings_df["goals_for"], errors="coerce")
        - pd.to_numeric(standings_df["goals_against"], errors="coerce")
    )
    actual_goal_difference = pd.to_numeric(
        standings_df["goal_difference"],
        errors="coerce",
    )
    bad_goal_difference = standings_df[
        expected_goal_difference != actual_goal_difference
    ]
    checks["teams_with_bad_goal_difference"] = int(len(bad_goal_difference))
    if not bad_goal_difference.empty:
        errors.append("goal_difference must equal goals_for - goals_against.")

    return _validation_result(checks, warnings, errors)


def validate_qualifiers_integrity(qualifiers_df: pd.DataFrame) -> dict:
    """Validate Round of 32 qualifier composition."""
    errors: list[str] = []
    warnings: list[str] = []
    checks: dict[str, Any] = {}
    required_columns = [
        "group_name",
        "team_name",
        "group_rank",
        "qualification_type",
    ]
    missing_columns = _missing_columns(qualifiers_df, required_columns)
    checks["missing_columns"] = missing_columns
    if missing_columns:
        errors.append(f"Missing qualifier columns: {', '.join(missing_columns)}")
        return _validation_result(checks, warnings, errors)

    checks["qualifier_count"] = int(len(qualifiers_df))
    if len(qualifiers_df) != EXPECTED_QUALIFIERS:
        errors.append(f"Expected {EXPECTED_QUALIFIERS} qualifiers, found {len(qualifiers_df)}.")

    type_counts = _int_dict(qualifiers_df["qualification_type"].value_counts())
    checks["qualification_type_counts"] = type_counts
    if type_counts.get("group_top_2", 0) != EXPECTED_TOP_TWO_QUALIFIERS:
        errors.append("Expected 24 group_top_2 qualifiers.")
    if type_counts.get("best_third", 0) != EXPECTED_BEST_THIRD_QUALIFIERS:
        errors.append("Expected 8 best_third qualifiers.")

    duplicate_teams = sorted(
        qualifiers_df.loc[
            qualifiers_df["team_name"].duplicated(),
            "team_name",
        ].dropna().astype(str).unique().tolist()
    )
    checks["duplicate_teams"] = duplicate_teams
    if duplicate_teams:
        errors.append(f"Duplicate qualified teams found: {duplicate_teams}.")

    missing_group_rank = int(qualifiers_df["group_rank"].isna().sum())
    checks["missing_group_rank_count"] = missing_group_rank
    if missing_group_rank:
        errors.append("All qualifiers must include group_rank.")

    qualifiers_per_group = _int_dict(qualifiers_df.groupby("group_name")["team_name"].count())
    checks["qualifiers_per_group"] = qualifiers_per_group
    groups_above_three = {
        group: count for group, count in qualifiers_per_group.items() if count > 3
    }
    if groups_above_three:
        errors.append(
            "No group should have more than 3 qualifiers in this format; "
            f"mismatches: {groups_above_three}."
        )

    return _validation_result(checks, warnings, errors)


def validate_knockout_integrity(knockout_results_df: pd.DataFrame) -> dict:
    """Validate knockout round sizes and winner consistency."""
    errors: list[str] = []
    warnings: list[str] = []
    checks: dict[str, Any] = {}
    required_columns = ["round_name", "match_id", "team_a", "team_b", "winner"]
    missing_columns = _missing_columns(knockout_results_df, required_columns)
    checks["missing_columns"] = missing_columns
    if missing_columns:
        errors.append(f"Missing knockout columns: {', '.join(missing_columns)}")
        return _validation_result(checks, warnings, errors)

    round_counts = _int_dict(knockout_results_df["round_name"].value_counts())
    checks["round_counts"] = round_counts
    for round_name, expected_count in KNOCKOUT_ROUND_COUNTS.items():
        actual_count = round_counts.get(round_name, 0)
        if actual_count != expected_count:
            errors.append(
                f"{round_name} should have {expected_count} matches, found {actual_count}."
            )

    missing_winners = int(knockout_results_df["winner"].isna().sum())
    checks["matches_without_winner"] = missing_winners
    if missing_winners:
        errors.append("Every knockout match must have a winner.")

    invalid_winner_mask = ~(
        (knockout_results_df["winner"] == knockout_results_df["team_a"])
        | (knockout_results_df["winner"] == knockout_results_df["team_b"])
    )
    invalid_winners = int(invalid_winner_mask.sum())
    checks["invalid_winner_count"] = invalid_winners
    if invalid_winners:
        errors.append("Every knockout winner must be either team_a or team_b.")

    self_matches = int((knockout_results_df["team_a"] == knockout_results_df["team_b"]).sum())
    checks["self_matches"] = self_matches
    if self_matches:
        errors.append("Found knockout matches where team_a equals team_b.")

    final_rows = knockout_results_df[knockout_results_df["round_name"] == "Final"]
    champion = None
    if len(final_rows) == 1 and pd.notna(final_rows.iloc[0]["winner"]):
        champion = str(final_rows.iloc[0]["winner"])
    checks["champion"] = champion
    if champion is None:
        errors.append("Final champion could not be resolved.")

    return _validation_result(checks, warnings, errors)


def validate_tournament_run_integrity(tournament_result: dict) -> dict:
    """Validate one simulate_tournament_once result."""
    errors: list[str] = []
    warnings: list[str] = []
    checks: dict[str, Any] = {}
    missing_keys = [
        key for key in REQUIRED_TOURNAMENT_RESULT_KEYS if key not in tournament_result
    ]
    checks["missing_keys"] = missing_keys
    if missing_keys:
        errors.append(f"Missing tournament result keys: {', '.join(missing_keys)}")
        return _validation_result(checks, warnings, errors)

    expected_lengths = {
        "round_of_32_teams": 32,
        "round_of_16_teams": 16,
        "quarterfinalists": 8,
        "semifinalists": 4,
    }
    for key, expected_length in expected_lengths.items():
        actual_length = len(tournament_result.get(key, []))
        checks[f"{key}_count"] = int(actual_length)
        if actual_length != expected_length:
            errors.append(f"{key} should contain {expected_length} teams.")

    champion = tournament_result.get("champion")
    runner_up = tournament_result.get("runner_up")
    checks["has_champion"] = bool(champion)
    checks["has_runner_up"] = bool(runner_up)
    if not champion:
        errors.append("Tournament result must include a champion.")
    if not runner_up:
        errors.append("Tournament result must include a runner_up.")
    if champion and runner_up and champion == runner_up:
        errors.append("Champion and runner_up cannot be the same team.")

    nested_validations = {
        "group_stage": validate_group_stage_integrity(tournament_result["group_results"]),
        "standings": validate_standings_integrity(tournament_result["group_standings"]),
        "qualifiers": validate_qualifiers_integrity(tournament_result["qualifiers"]),
        "knockout": validate_knockout_integrity(tournament_result["knockout_results"]),
    }
    checks["nested_validation_is_valid"] = {
        name: validation["is_valid"] for name, validation in nested_validations.items()
    }
    for name, validation in nested_validations.items():
        if not validation["is_valid"]:
            errors.append(f"Nested {name} validation failed.")

    return _validation_result(checks, warnings, errors)


def validate_tournament_runs_df(runs_df: pd.DataFrame) -> dict:
    """Validate aggregate multi-run tournament output."""
    errors: list[str] = []
    warnings: list[str] = []
    checks: dict[str, Any] = {}
    missing_columns = _missing_columns(runs_df, EXPECTED_RUNS_COLUMNS)
    checks["missing_columns"] = missing_columns
    if missing_columns:
        errors.append(f"Missing tournament runs columns: {', '.join(missing_columns)}")
        return _validation_result(checks, warnings, errors)

    checks["row_count"] = int(len(runs_df))
    duplicate_run_ids = int(runs_df["run_id"].duplicated().sum())
    checks["duplicate_run_ids"] = duplicate_run_ids
    if duplicate_run_ids:
        errors.append("run_id values must be unique.")

    null_champions = int(runs_df["champion"].isna().sum())
    null_runner_ups = int(runs_df["runner_up"].isna().sum())
    checks["null_champions"] = null_champions
    checks["null_runner_ups"] = null_runner_ups
    if null_champions:
        errors.append("All runs must include champion.")
    if null_runner_ups:
        errors.append("All runs must include runner_up.")

    same_finalists = int((runs_df["champion"] == runs_df["runner_up"]).sum())
    checks["champion_equals_runner_up_count"] = same_finalists
    if same_finalists:
        errors.append("Champion and runner_up cannot match in any run.")

    run_ids = pd.to_numeric(runs_df["run_id"], errors="coerce")
    inferred_expected_rows = int(run_ids.max()) if not run_ids.dropna().empty else None
    checks["inferred_expected_rows"] = inferred_expected_rows
    if inferred_expected_rows is not None and inferred_expected_rows != len(runs_df):
        warnings.append(
            "Row count does not match max run_id; this may indicate filtered runs."
        )

    return _validation_result(checks, warnings, errors)


def validate_phase_probabilities(summary_dict: dict) -> dict:
    """Validate phase probability fields and probability ranges."""
    errors: list[str] = []
    warnings: list[str] = []
    checks: dict[str, Any] = {}
    missing_keys = [key for key in PHASE_PROBABILITY_KEYS if key not in summary_dict]
    checks["missing_keys"] = missing_keys
    if missing_keys:
        errors.append(f"Missing phase probability keys: {', '.join(missing_keys)}")
        return _validation_result(checks, warnings, errors)

    phase_sums = {}
    out_of_range: dict[str, dict[str, float]] = {}
    for key in PHASE_PROBABILITY_KEYS:
        probabilities = summary_dict.get(key, {}) or {}
        phase_sums[key] = round(_sum_probabilities(probabilities), 6)
        bad_values = {
            team: probability
            for team, probability in probabilities.items()
            if not _probability_in_range(probability)
        }
        if bad_values:
            out_of_range[key] = bad_values

    checks["phase_probability_sums"] = phase_sums
    checks["out_of_range_probabilities"] = out_of_range
    if out_of_range:
        errors.append("Found phase probabilities outside [0, 1].")

    champion_sum = phase_sums["champion_probabilities"]
    if abs(champion_sum - 1.0) > 0.01:
        errors.append(
            f"champion_probabilities should sum approximately to 1; found {champion_sum}."
        )

    expected_phase_totals = {
        "final_appearance_probabilities": 2.0,
        "semifinal_appearance_probabilities": 4.0,
        "quarterfinal_appearance_probabilities": 8.0,
        "round_of_16_probabilities": 16.0,
        "round_of_32_probabilities": 32.0,
    }
    for key, expected_sum in expected_phase_totals.items():
        actual_sum = phase_sums[key]
        if abs(actual_sum - expected_sum) > 0.05:
            warnings.append(
                f"{key} sums to {actual_sum}; expected about {expected_sum}."
            )

    return _validation_result(checks, warnings, errors)


def validate_sample_scenario_quality(
    teams_df: pd.DataFrame,
    ratings_df: pd.DataFrame | None = None,
) -> dict:
    """Validate sample scenario structure and rating coverage."""
    errors: list[str] = []
    warnings: list[str] = []
    checks: dict[str, Any] = {}
    required_columns = ["tournament_id", "tournament_name", "group_name", "team_name"]
    missing_columns = _missing_columns(teams_df, required_columns)
    checks["missing_columns"] = missing_columns
    if missing_columns:
        errors.append(f"Missing sample scenario columns: {', '.join(missing_columns)}")
        return _validation_result(checks, warnings, errors)

    team_count = int(len(teams_df))
    group_count = int(teams_df["group_name"].nunique())
    teams_per_group = _int_dict(teams_df.groupby("group_name")["team_name"].count())
    duplicate_teams = sorted(
        teams_df.loc[
            teams_df["team_name"].duplicated(),
            "team_name",
        ].dropna().astype(str).unique().tolist()
    )
    checks.update(
        {
            "team_count": team_count,
            "group_count": group_count,
            "teams_per_group": teams_per_group,
            "duplicate_teams": duplicate_teams,
        }
    )
    if team_count != 48:
        errors.append(f"Expected 48 sample teams, found {team_count}.")
    if group_count != 12:
        errors.append(f"Expected 12 sample groups, found {group_count}.")
    bad_group_sizes = {
        group: count for group, count in teams_per_group.items() if count != 4
    }
    if bad_group_sizes:
        errors.append(f"Each sample group should have 4 teams; mismatches: {bad_group_sizes}.")
    if duplicate_teams:
        errors.append(f"Duplicate sample teams found: {duplicate_teams}.")

    if ratings_df is None:
        warnings.append("ratings_df not provided; rating coverage checks were skipped.")
        return _validation_result(checks, warnings, errors)

    rating_name_column = (
        "model_team_name" if "model_team_name" in ratings_df.columns else "team_name"
    )
    if rating_name_column not in ratings_df.columns:
        warnings.append("ratings_df has no model_team_name or team_name column.")
        return _validation_result(checks, warnings, errors)

    ratings = ratings_df.copy()
    merged = teams_df.merge(
        ratings,
        left_on="team_name",
        right_on=rating_name_column,
        how="left",
        suffixes=("", "_rating"),
    )
    missing_rating_teams = sorted(
        merged.loc[merged[rating_name_column].isna(), "team_name"]
        .dropna()
        .astype(str)
        .unique()
        .tolist()
    )
    checks["missing_rating_teams"] = missing_rating_teams
    if missing_rating_teams:
        errors.append(f"Teams missing from model ratings: {missing_rating_teams}.")

    if "is_model_eligible" in merged.columns:
        eligible = merged["is_model_eligible"].fillna(False).astype(bool)
        non_eligible_teams = sorted(
            merged.loc[~eligible, "team_name"].dropna().astype(str).unique().tolist()
        )
        checks["non_model_eligible_teams"] = non_eligible_teams
        checks["non_model_eligible_count"] = len(non_eligible_teams)
        if non_eligible_teams:
            warnings.append(
                f"{len(non_eligible_teams)} sample teams are not model eligible: "
                + ", ".join(non_eligible_teams)
            )
        if len(non_eligible_teams) > 8:
            warnings.append("More than 8 sample teams are not model eligible.")

    if "sample_size_label" in merged.columns:
        label_counts = _int_dict(merged["sample_size_label"].value_counts(dropna=False))
        very_low_teams = sorted(
            merged.loc[
                merged["sample_size_label"] == "very_low_sample",
                "team_name",
            ].dropna().astype(str).unique().tolist()
        )
        checks["sample_size_label_distribution"] = label_counts
        checks["very_low_sample_teams"] = very_low_teams
        if very_low_teams:
            warnings.append(
                f"{len(very_low_teams)} sample teams have very_low_sample: "
                + ", ".join(very_low_teams)
            )

    if "rating_tier" in merged.columns:
        checks["rating_tier_distribution"] = _int_dict(
            merged["rating_tier"].value_counts(dropna=False)
        )

    return _validation_result(checks, warnings, errors)


def build_world_cup_2026_validation_report(
    teams_df: pd.DataFrame,
    tournament_result: dict,
    runs_df: pd.DataFrame | None = None,
    summary_dict: dict | None = None,
    ratings_df: pd.DataFrame | None = None,
) -> dict:
    """Build a serializable validation report for the World Cup 2026 format engine."""
    group_stage_validation = validate_group_stage_integrity(
        tournament_result.get("group_results", pd.DataFrame())
    )
    standings_validation = validate_standings_integrity(
        tournament_result.get("group_standings", pd.DataFrame())
    )
    qualifiers_validation = validate_qualifiers_integrity(
        tournament_result.get("qualifiers", pd.DataFrame())
    )
    knockout_validation = validate_knockout_integrity(
        tournament_result.get("knockout_results", pd.DataFrame())
    )
    tournament_run_validation = validate_tournament_run_integrity(tournament_result)
    runs_df_validation = (
        validate_tournament_runs_df(runs_df) if runs_df is not None else None
    )
    phase_probability_validation = (
        validate_phase_probabilities(summary_dict) if summary_dict is not None else None
    )
    sample_scenario_quality = validate_sample_scenario_quality(teams_df, ratings_df)

    validations = [
        group_stage_validation,
        standings_validation,
        qualifiers_validation,
        knockout_validation,
        tournament_run_validation,
        sample_scenario_quality,
    ]
    if runs_df_validation is not None:
        validations.append(runs_df_validation)
    if phase_probability_validation is not None:
        validations.append(phase_probability_validation)

    return {
        "overall_is_valid": all(validation["is_valid"] for validation in validations),
        "group_stage_validation": group_stage_validation,
        "standings_validation": standings_validation,
        "qualifiers_validation": qualifiers_validation,
        "knockout_validation": knockout_validation,
        "tournament_run_validation": tournament_run_validation,
        "runs_df_validation": runs_df_validation,
        "phase_probability_validation": phase_probability_validation,
        "sample_scenario_quality": sample_scenario_quality,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


def _validation_result(checks: dict, warnings: list[str], errors: list[str]) -> dict:
    return {
        "is_valid": len(errors) == 0,
        "checks": _to_serializable(checks),
        "warnings": warnings,
        "errors": errors,
    }


def _missing_columns(df: pd.DataFrame, required_columns: list[str]) -> list[str]:
    return [column for column in required_columns if column not in df.columns]


def _team_appearance_counts(group_results_df: pd.DataFrame) -> dict[str, int]:
    team_counts = pd.concat(
        [
            group_results_df["team_a"],
            group_results_df["team_b"],
        ],
        ignore_index=True,
    ).value_counts()
    return _int_dict(team_counts)


def _int_dict(series: pd.Series) -> dict:
    return {str(index): int(value) for index, value in series.items()}


def _sum_probabilities(probabilities: dict) -> float:
    return float(sum(float(value) for value in probabilities.values()))


def _probability_in_range(value: Any) -> bool:
    try:
        probability = float(value)
    except (TypeError, ValueError):
        return False
    return 0.0 <= probability <= 1.0


def _to_serializable(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _to_serializable(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_to_serializable(item) for item in value]
    if hasattr(value, "item"):
        return value.item()
    return value
