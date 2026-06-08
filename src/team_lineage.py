"""Team lineage and model-ready rating calibration utilities."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from src.config import DEFAULT_ENCODING
from src.entities import normalize_team_name
from src.ratings import RATINGS_DATA_DIR, build_internal_team_ratings

MODEL_TEAM_RATING_COLUMNS = [
    "model_team_name",
    "historical_sources",
    "team_status",
    "matches_played",
    "wins",
    "draws",
    "losses",
    "goals_for",
    "goals_against",
    "goal_difference",
    "win_rate",
    "avg_goals_for",
    "avg_goals_against",
    "tournaments_played",
    "first_tournament_year",
    "last_tournament_year",
    "power_rating",
    "reliability_score",
    "adjusted_power_rating",
    "sample_size_label",
    "is_model_eligible",
    "ranking_score",
    "rating_tier",
    "lineage_notes",
]


def get_default_team_lineage_map() -> dict[str, dict[str, str | None]]:
    """Return the default historical-to-model team lineage mapping."""
    return {
        "West Germany": {
            "model_team_name": "Germany",
            "team_status": "active_lineage",
            "lineage_notes": "Consolidated into Germany for model-oriented ratings.",
        },
        "Germany": {
            "model_team_name": "Germany",
            "team_status": "active",
            "lineage_notes": "Active national team.",
        },
        "Brazil": {
            "model_team_name": "Brazil",
            "team_status": "active",
            "lineage_notes": "Active national team.",
        },
        "Argentina": {
            "model_team_name": "Argentina",
            "team_status": "active",
            "lineage_notes": "Active national team.",
        },
        "Italy": {
            "model_team_name": "Italy",
            "team_status": "active",
            "lineage_notes": "Active national team.",
        },
        "France": {
            "model_team_name": "France",
            "team_status": "active",
            "lineage_notes": "Active national team.",
        },
        "Netherlands": {
            "model_team_name": "Netherlands",
            "team_status": "active",
            "lineage_notes": "Active national team.",
        },
        "England": {
            "model_team_name": "England",
            "team_status": "active",
            "lineage_notes": "Active national team.",
        },
        "Spain": {
            "model_team_name": "Spain",
            "team_status": "active",
            "lineage_notes": "Active national team.",
        },
        "Uruguay": {
            "model_team_name": "Uruguay",
            "team_status": "active",
            "lineage_notes": "Active national team.",
        },
        "Portugal": {
            "model_team_name": "Portugal",
            "team_status": "active",
            "lineage_notes": "Active national team.",
        },
        "Belgium": {
            "model_team_name": "Belgium",
            "team_status": "active",
            "lineage_notes": "Active national team.",
        },
        "Croatia": {
            "model_team_name": "Croatia",
            "team_status": "active",
            "lineage_notes": "Active national team.",
        },
        "Sweden": {
            "model_team_name": "Sweden",
            "team_status": "active",
            "lineage_notes": "Active national team.",
        },
        "Poland": {
            "model_team_name": "Poland",
            "team_status": "active",
            "lineage_notes": "Active national team.",
        },
        "Turkey": {
            "model_team_name": "Turkey",
            "team_status": "active",
            "lineage_notes": "Active national team.",
        },
        "Soviet Union": {
            "model_team_name": None,
            "team_status": "legacy",
            "lineage_notes": "Legacy team; not automatically mapped to Russia.",
        },
        "Yugoslavia": {
            "model_team_name": None,
            "team_status": "legacy",
            "lineage_notes": "Legacy team; not automatically mapped to Serbia.",
        },
        "Czechoslovakia": {
            "model_team_name": None,
            "team_status": "legacy",
            "lineage_notes": "Legacy team; not automatically mapped to Czech Republic.",
        },
        "East Germany": {
            "model_team_name": None,
            "team_status": "legacy",
            "lineage_notes": "Legacy team; not automatically mapped to Germany.",
        },
    }


def _lineage_entry(team_name: object) -> dict[str, str | None]:
    normalized_name = normalize_team_name(team_name)
    if normalized_name is None:
        return {
            "model_team_name": None,
            "team_status": "unknown",
            "lineage_notes": "Missing team name.",
        }

    lineage_map = get_default_team_lineage_map()
    lookup = {key.casefold(): value for key, value in lineage_map.items()}
    mapped = lookup.get(normalized_name.casefold())
    if mapped is not None:
        return mapped

    return {
        "model_team_name": normalized_name,
        "team_status": "active_unknown",
        "lineage_notes": "No explicit lineage mapping; retained original team name.",
    }


def normalize_model_team_name(team_name: object) -> str | None:
    """Return the model-oriented team name for a historical team name."""
    return _lineage_entry(team_name)["model_team_name"]


def get_team_status(team_name: object) -> str:
    """Return lineage status for a historical team name."""
    return str(_lineage_entry(team_name)["team_status"])


def apply_team_lineage(features_or_ratings_df: pd.DataFrame) -> pd.DataFrame:
    """Add historical/model team lineage columns without mutating input."""
    result = features_or_ratings_df.copy()
    if "team_name" in result.columns:
        source_names = result["team_name"]
    elif "historical_team_name" in result.columns:
        source_names = result["historical_team_name"]
    else:
        source_names = pd.Series([None] * len(result), index=result.index)

    result["historical_team_name"] = source_names.map(normalize_team_name)
    entries = result["historical_team_name"].map(_lineage_entry)
    result["model_team_name"] = entries.map(lambda entry: entry["model_team_name"])
    result["team_status"] = entries.map(lambda entry: entry["team_status"])
    result["lineage_notes"] = entries.map(lambda entry: entry["lineage_notes"])
    return result


def _numeric_column(df: pd.DataFrame, column: str) -> pd.Series:
    if column not in df.columns:
        return pd.Series([0] * len(df), index=df.index, dtype="float64")

    return pd.to_numeric(df[column], errors="coerce").fillna(0)


def _safe_rate_series(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    safe_denominator = denominator.replace(0, pd.NA)
    return (numerator / safe_denominator).fillna(0).round(4)


def _join_unique(values: pd.Series) -> str:
    unique_values = [str(value) for value in values.dropna().unique()]
    return "; ".join(sorted(unique_values))


def _aggregate_team_status(values: pd.Series) -> str:
    statuses = set(values.dropna())
    if "active_lineage" in statuses:
        return "active_lineage"
    if "active" in statuses:
        return "active"
    if "active_unknown" in statuses:
        return "active_unknown"
    if "legacy" in statuses:
        return "legacy"
    return "unknown"


def _filter_modelable(
    lineage_df: pd.DataFrame,
    exclude_legacy: bool,
) -> pd.DataFrame:
    result = lineage_df.copy()
    if exclude_legacy:
        result = result[result["team_status"] != "legacy"].copy()

    return result[result["model_team_name"].notna()].copy()


def aggregate_lineage_features(
    features_df: pd.DataFrame,
    exclude_legacy: bool = True,
) -> pd.DataFrame:
    """Consolidate historical features by model team name."""
    lineage = apply_team_lineage(features_df)
    modelable = _filter_modelable(lineage, exclude_legacy)
    if modelable.empty:
        return pd.DataFrame()

    sum_columns = [
        "matches_played",
        "wins",
        "draws",
        "losses",
        "goals_for",
        "goals_against",
        "tournaments_played",
        "group_stage_matches",
        "knockout_matches",
        "final_matches",
        "titles",
        "runner_up_finishes",
        "third_place_finishes",
        "fourth_place_finishes",
        "penalty_shootouts",
        "penalty_shootout_wins",
        "penalty_kicks_taken",
        "penalty_kicks_converted",
    ]
    for column in sum_columns:
        modelable[column] = _numeric_column(modelable, column)

    grouped = modelable.groupby("model_team_name", dropna=False)
    aggregated = grouped[sum_columns].sum().reset_index()
    aggregated["historical_sources"] = grouped["historical_team_name"].agg(
        _join_unique
    ).values
    aggregated["team_status"] = grouped["team_status"].agg(_aggregate_team_status).values
    aggregated["lineage_notes"] = grouped["lineage_notes"].agg(_join_unique).values

    for year_column, reducer in (
        ("first_tournament_year", "min"),
        ("last_tournament_year", "max"),
    ):
        if year_column in modelable.columns:
            years = pd.to_numeric(modelable[year_column], errors="coerce")
            year_frame = modelable[["model_team_name"]].copy()
            year_frame[year_column] = years
            reduced_years = (
                year_frame.groupby("model_team_name", dropna=False)[year_column]
                .agg(reducer)
                .reset_index()
            )
            aggregated = aggregated.merge(
                reduced_years,
                on="model_team_name",
                how="left",
            )
        else:
            aggregated[year_column] = None

    aggregated["goal_difference"] = (
        aggregated["goals_for"] - aggregated["goals_against"]
    )
    aggregated["win_rate"] = _safe_rate_series(
        aggregated["wins"],
        aggregated["matches_played"],
    )
    aggregated["draw_rate"] = _safe_rate_series(
        aggregated["draws"],
        aggregated["matches_played"],
    )
    aggregated["loss_rate"] = _safe_rate_series(
        aggregated["losses"],
        aggregated["matches_played"],
    )
    aggregated["avg_goals_for"] = _safe_rate_series(
        aggregated["goals_for"],
        aggregated["matches_played"],
    )
    aggregated["avg_goals_against"] = _safe_rate_series(
        aggregated["goals_against"],
        aggregated["matches_played"],
    )
    aggregated["penalty_conversion_rate"] = _safe_rate_series(
        aggregated["penalty_kicks_converted"],
        aggregated["penalty_kicks_taken"],
    )
    aggregated["team_name"] = aggregated["model_team_name"]
    aggregated["team_id"] = aggregated["model_team_name"]

    return aggregated.sort_values(
        ["matches_played", "model_team_name"],
        ascending=[False, True],
    ).reset_index(drop=True)


def aggregate_lineage_ratings(
    ratings_df: pd.DataFrame,
    exclude_legacy: bool = True,
) -> pd.DataFrame:
    """Consolidate internal ratings by model team name using match weights."""
    lineage = apply_team_lineage(ratings_df)
    modelable = _filter_modelable(lineage, exclude_legacy)
    if modelable.empty:
        return pd.DataFrame()

    modelable["matches_played"] = _numeric_column(modelable, "matches_played")
    rating_columns = [
        "historical_strength_score",
        "attack_rating",
        "defense_rating",
        "experience_rating",
        "penalty_rating",
        "tournament_success_rating",
        "power_rating",
    ]
    for column in rating_columns:
        modelable[column] = _numeric_column(modelable, column)

    rows: list[dict[str, Any]] = []
    for model_team_name, group in modelable.groupby("model_team_name", dropna=False):
        weights = group["matches_played"]
        weight_sum = weights.sum()
        row: dict[str, Any] = {
            "model_team_name": model_team_name,
            "historical_sources": _join_unique(group["historical_team_name"]),
            "team_status": _aggregate_team_status(group["team_status"]),
            "lineage_notes": _join_unique(group["lineage_notes"]),
            "matches_played": int(weight_sum),
        }
        for column in rating_columns:
            if weight_sum > 0:
                row[column] = round(float((group[column] * weights).sum() / weight_sum), 2)
            else:
                row[column] = round(float(group[column].mean()), 2)
        rows.append(row)

    return pd.DataFrame(rows).sort_values(
        ["power_rating", "model_team_name"],
        ascending=[False, True],
    ).reset_index(drop=True)


def compute_reliability_score(
    matches_played: int,
    tournaments_played: int | None = None,
) -> float:
    """Return a 0-1 reliability score based mainly on sample size."""
    matches = max(float(matches_played or 0), 0.0)
    if tournaments_played is None:
        return round(min(1.0, matches / 50.0), 4)

    tournaments = max(float(tournaments_played or 0), 0.0)
    reliability = min(1.0, ((matches / 50.0) * 0.9) + ((tournaments / 10.0) * 0.1))
    return round(reliability, 4)


def compute_adjusted_power_rating(
    power_rating: float,
    reliability_score: float,
    baseline: float = 50.0,
) -> float:
    """Move low-reliability ratings toward a neutral baseline."""
    if power_rating is None or pd.isna(power_rating):
        return round(baseline, 2)

    reliability = min(max(float(reliability_score or 0), 0.0), 1.0)
    adjusted = baseline + ((float(power_rating) - baseline) * reliability)
    return round(adjusted, 2)


def assign_sample_size_label(matches_played: int) -> str:
    """Label the available sample size for model-oriented ranking."""
    if matches_played is None or pd.isna(matches_played):
        return "no_sample"

    matches = int(matches_played)
    if matches >= 50:
        return "high_sample"
    if matches >= 20:
        return "medium_sample"
    if matches >= 10:
        return "low_sample"
    if matches >= 1:
        return "very_low_sample"
    return "no_sample"


def is_model_eligible(
    matches_played: int,
    team_status: str | None = None,
) -> bool:
    """Return whether a team is eligible for the primary model ranking."""
    if team_status == "legacy":
        return False

    if matches_played is None or pd.isna(matches_played):
        return False

    return int(matches_played) >= 10


def compute_ranking_score(
    adjusted_power_rating: float,
    is_model_eligible: bool,
) -> float | None:
    """Return the ranking score only for model-eligible teams."""
    if not is_model_eligible:
        return None

    if adjusted_power_rating is None or pd.isna(adjusted_power_rating):
        return None

    return float(adjusted_power_rating)


def build_model_team_ratings(
    features_df: pd.DataFrame,
    ratings_df: pd.DataFrame | None = None,
    exclude_legacy: bool = True,
) -> pd.DataFrame:
    """Build model-ready ratings after lineage consolidation and calibration."""
    aggregated_features = aggregate_lineage_features(
        features_df,
        exclude_legacy=exclude_legacy,
    )
    if aggregated_features.empty:
        return pd.DataFrame(columns=MODEL_TEAM_RATING_COLUMNS)

    rating_input = aggregated_features.copy()
    rating_input["team_name"] = rating_input["model_team_name"]
    rating_input["team_id"] = rating_input["model_team_name"]
    recalibrated_ratings = build_internal_team_ratings(rating_input)
    recalibrated_ratings = recalibrated_ratings.rename(
        columns={"team_name": "model_team_name"}
    )

    model_ratings = aggregated_features.merge(
        recalibrated_ratings[["model_team_name", "power_rating", "rating_tier"]],
        on="model_team_name",
        how="left",
    )
    model_ratings["reliability_score"] = model_ratings.apply(
        lambda row: compute_reliability_score(
            int(row["matches_played"]),
            int(row["tournaments_played"]),
        ),
        axis=1,
    )
    model_ratings["adjusted_power_rating"] = model_ratings.apply(
        lambda row: compute_adjusted_power_rating(
            row["power_rating"],
            row["reliability_score"],
        ),
        axis=1,
    )
    model_ratings["sample_size_label"] = model_ratings["matches_played"].map(
        assign_sample_size_label
    )
    model_ratings["is_model_eligible"] = model_ratings.apply(
        lambda row: is_model_eligible(
            int(row["matches_played"]),
            row["team_status"],
        ),
        axis=1,
    )
    model_ratings["ranking_score"] = model_ratings.apply(
        lambda row: compute_ranking_score(
            row["adjusted_power_rating"],
            bool(row["is_model_eligible"]),
        ),
        axis=1,
    )

    if ratings_df is not None and not ratings_df.empty:
        aggregate_lineage_ratings(ratings_df, exclude_legacy=exclude_legacy)

    return model_ratings.sort_values(
        [
            "is_model_eligible",
            "ranking_score",
            "adjusted_power_rating",
            "matches_played",
            "model_team_name",
        ],
        ascending=[False, False, False, False, True],
        na_position="last",
    ).reset_index(drop=True)[MODEL_TEAM_RATING_COLUMNS]


def save_model_team_ratings(
    model_ratings_df: pd.DataFrame,
    output_path: Path | None = None,
) -> Path:
    """Save model-ready team ratings and return the output path."""
    resolved_output_path = output_path or RATINGS_DATA_DIR / "team_model_ratings.csv"
    resolved_output_path.parent.mkdir(parents=True, exist_ok=True)
    model_ratings_df.to_csv(
        resolved_output_path,
        index=False,
        encoding=DEFAULT_ENCODING,
    )
    return resolved_output_path
