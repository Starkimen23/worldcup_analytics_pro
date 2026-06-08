"""Official WC2026 group-stage generation, simulation and standings."""

from __future__ import annotations

from itertools import combinations
from typing import Any

import numpy as np
import pandas as pd

from src.fifa_ranking import normalize_team_name_for_fifa_merge
from src.wc2026_official_data import apply_team_aliases

GROUP_MATCH_COLUMNS = [
    "group_name",
    "match_number_in_group",
    "team_a",
    "team_b",
    "team_a_original_name",
    "team_b_original_name",
    "team_a_seed",
    "team_b_seed",
]


def generate_group_matches(groups_df: pd.DataFrame) -> pd.DataFrame:
    """Generate all 72 official group matches: 6 matches for each group."""
    groups = apply_team_aliases(groups_df, "team_name")
    records: list[dict[str, Any]] = []
    for group_name, group_df in groups.sort_values(["group_name", "seed"]).groupby("group_name"):
        teams = group_df.to_dict("records")
        for match_number, (team_a, team_b) in enumerate(combinations(teams, 2), start=1):
            records.append(
                {
                    "group_name": group_name,
                    "match_number_in_group": match_number,
                    "team_a": team_a["canonical_team_name"],
                    "team_b": team_b["canonical_team_name"],
                    "team_a_original_name": team_a["original_team_name"],
                    "team_b_original_name": team_b["original_team_name"],
                    "team_a_seed": int(team_a.get("seed", match_number)),
                    "team_b_seed": int(team_b.get("seed", match_number)),
                }
            )
    return pd.DataFrame(records, columns=GROUP_MATCH_COLUMNS)


def simulate_group_match(
    team_a: str,
    team_b: str,
    model_version: str,
    random_seed: int | None = None,
    poisson_model: Any | None = None,
) -> dict[str, Any]:
    """Simulate one group match using the existing Poisson model."""
    model = poisson_model or _load_poisson_model(model_version)
    probabilities = model.predict(team_a, team_b)
    matrix = model.predict_score_matrix(team_a, team_b).copy()
    rng = np.random.default_rng(random_seed)
    weights = matrix["probability"].to_numpy(dtype=float)
    weights = weights / weights.sum() if weights.sum() else np.full(len(matrix), 1 / len(matrix))
    sampled_index = int(rng.choice(len(matrix), p=weights))
    sampled = matrix.iloc[sampled_index]
    team_a_goals = int(sampled["team_a_goals"])
    team_b_goals = int(sampled["team_b_goals"])
    if team_a_goals > team_b_goals:
        winner: str | None = probabilities["team_a"]
        result_type = "team_a_win"
    elif team_b_goals > team_a_goals:
        winner = probabilities["team_b"]
        result_type = "team_b_win"
    else:
        winner = None
        result_type = "draw"

    return {
        "team_a": probabilities["team_a"],
        "team_b": probabilities["team_b"],
        "team_a_goals": team_a_goals,
        "team_b_goals": team_b_goals,
        "winner": winner,
        "result_type": result_type,
        "team_a_win_probability": probabilities["prob_team_a_win"],
        "draw_probability": probabilities["prob_draw"],
        "team_b_win_probability": probabilities["prob_team_b_win"],
        "expected_goals_team_a": probabilities["expected_goals_team_a"],
        "expected_goals_team_b": probabilities["expected_goals_team_b"],
        "top_scorelines": probabilities.get("top_scorelines", []),
        "rating_value_team_a": probabilities.get("rating_value_team_a"),
        "rating_value_team_b": probabilities.get("rating_value_team_b"),
    }


def simulate_group_stage_once(
    groups_df: pd.DataFrame,
    model_version: str = "ensemble_v3",
    random_seed: int | None = None,
    poisson_model: Any | None = None,
) -> dict[str, Any]:
    """Simulate the full official group stage once."""
    fixtures = generate_group_matches(groups_df)
    model = poisson_model or _load_poisson_model(model_version)
    fixtures = _resolve_fixture_team_names(fixtures, model)
    rng = np.random.default_rng(random_seed)
    records: list[dict[str, Any]] = []
    for fixture in fixtures.itertuples(index=False):
        simulated = simulate_group_match(
            fixture.team_a,
            fixture.team_b,
            model_version=model_version,
            random_seed=int(rng.integers(0, 2**31 - 1)),
            poisson_model=model,
        )
        records.append({**fixture._asdict(), **simulated})

    group_matches = pd.DataFrame(records)
    group_standings = build_group_standings(group_matches)
    third_place_table = rank_third_place_teams(group_standings)
    qualified = group_standings[group_standings["qualification_status"].isin(["qualified_direct", "qualified_best_third"])].copy()
    eliminated = group_standings[~group_standings["team_name"].isin(qualified["team_name"])].copy()
    return {
        "group_matches": group_matches,
        "group_standings": group_standings,
        "third_place_table": third_place_table,
        "qualified_teams": qualified,
        "eliminated_teams": eliminated,
    }


def build_group_standings(group_matches: pd.DataFrame) -> pd.DataFrame:
    """Build WC2026 group standings from simulated group matches."""
    rows: list[dict[str, Any]] = []
    for match in group_matches.itertuples(index=False):
        points_a, points_b = _points(match.team_a_goals, match.team_b_goals)
        rows.append(
            _team_row(
                match.group_name,
                match.team_a,
                match.team_a_goals,
                match.team_b_goals,
                points_a,
                getattr(match, "rating_value_team_a", None),
            )
        )
        rows.append(
            _team_row(
                match.group_name,
                match.team_b,
                match.team_b_goals,
                match.team_a_goals,
                points_b,
                getattr(match, "rating_value_team_b", None),
            )
        )
    if not rows:
        return pd.DataFrame()

    standings = (
        pd.DataFrame(rows)
        .groupby(["group_name", "team_name"], as_index=False)
        .agg(
            played=("played", "sum"),
            wins=("wins", "sum"),
            draws=("draws", "sum"),
            losses=("losses", "sum"),
            goals_for=("goals_for", "sum"),
            goals_against=("goals_against", "sum"),
            points=("points", "sum"),
            model_score=("model_score", "max"),
        )
    )
    standings["goal_difference"] = standings["goals_for"] - standings["goals_against"]
    standings = standings.sort_values(
        ["group_name", "points", "goal_difference", "goals_for", "model_score", "team_name"],
        ascending=[True, False, False, False, False, True],
    ).reset_index(drop=True)
    standings["group_position"] = standings.groupby("group_name").cumcount() + 1
    standings["group_rank"] = standings["group_position"]
    standings["qualification_status"] = standings["group_position"].map(
        lambda position: "qualified_direct" if position <= 2 else ("third_pending" if position == 3 else "eliminated")
    )
    third_table = rank_third_place_teams(standings)
    qualified_thirds = set(third_table.loc[third_table["qualified_as_third_place"], "team_name"])
    standings.loc[standings["team_name"].isin(qualified_thirds), "qualification_status"] = "qualified_best_third"
    standings.loc[(standings["group_position"] == 3) & ~standings["team_name"].isin(qualified_thirds), "qualification_status"] = "eliminated"
    return standings[
        [
            "group_name",
            "team_name",
            "played",
            "wins",
            "draws",
            "losses",
            "goals_for",
            "goals_against",
            "goal_difference",
            "points",
            "model_score",
            "group_position",
            "group_rank",
            "qualification_status",
        ]
    ]


def rank_third_place_teams(group_standings: pd.DataFrame) -> pd.DataFrame:
    """Rank the 12 third-place teams and mark the best eight as qualified."""
    if group_standings.empty:
        return pd.DataFrame()
    position_column = "group_position" if "group_position" in group_standings.columns else "group_rank"
    thirds = group_standings[group_standings[position_column] == 3].copy()
    thirds = thirds.sort_values(
        ["points", "goal_difference", "goals_for", "model_score", "team_name"],
        ascending=[False, False, False, False, True],
    ).reset_index(drop=True)
    thirds["third_place_rank"] = thirds.index + 1
    thirds["qualified_as_third_place"] = thirds["third_place_rank"] <= 8
    return thirds


def _points(goals_a: int, goals_b: int) -> tuple[int, int]:
    if goals_a > goals_b:
        return 3, 0
    if goals_b > goals_a:
        return 0, 3
    return 1, 1


def _team_row(
    group_name: str,
    team_name: str,
    goals_for: int,
    goals_against: int,
    points: int,
    model_score: float | None,
) -> dict[str, Any]:
    return {
        "group_name": group_name,
        "team_name": team_name,
        "played": 1,
        "wins": int(points == 3),
        "draws": int(points == 1),
        "losses": int(points == 0),
        "goals_for": int(goals_for),
        "goals_against": int(goals_against),
        "points": int(points),
        "model_score": float(model_score) if model_score is not None and not pd.isna(model_score) else 50.0,
    }


def _load_poisson_model(model_version: str):
    from backend.services.model_service import get_poisson_model

    return get_poisson_model(model_version)


def _resolve_fixture_team_names(fixtures: pd.DataFrame, model: Any) -> pd.DataFrame:
    """Map official/FIFA display names to model names when they differ."""
    if not hasattr(model, "team_table") or model.team_table.empty:
        return fixtures
    lookup: dict[str | None, str] = {}
    for row in model.team_table.itertuples(index=False):
        model_name = getattr(row, "model_team_name", None)
        if pd.isna(model_name):
            continue
        for column in ("model_team_name", "team_name", "fifa_team_name"):
            value = getattr(row, column, None)
            if value is not None and not pd.isna(value):
                lookup[_normalize_key(value)] = str(model_name)
    resolved = fixtures.copy()
    resolved["team_a"] = resolved["team_a"].map(lambda value: lookup.get(_normalize_key(value), value))
    resolved["team_b"] = resolved["team_b"].map(lambda value: lookup.get(_normalize_key(value), value))
    return resolved


def _normalize_key(value: object) -> str | None:
    return normalize_team_name_for_fifa_merge(value)
