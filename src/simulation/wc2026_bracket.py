"""Configurable WC2026 knockout bracket helpers."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from src.config import DEFAULT_ENCODING
from src.paths import FIFA_EXTERNAL_DIR

BRACKET_SLOTS_PATH = FIFA_EXTERNAL_DIR / "world_cup_2026_bracket_slots.csv"
VALID_ROUNDS = ["Round of 32", "Round of 16", "Quarter-finals", "Semi-finals", "Final"]
ROUND_OUTPUT_KEYS = {
    "Round of 32": "round_of_32",
    "Round of 16": "round_of_16",
    "Quarter-finals": "quarterfinals",
    "Semi-finals": "semifinals",
    "Final": "final",
}


def load_bracket_slots(path=None) -> pd.DataFrame:
    """Load bracket slots from local CSV config."""
    resolved = path or BRACKET_SLOTS_PATH
    if not resolved.exists():
        raise FileNotFoundError(f"Bracket slots file not found: {resolved}")
    return pd.read_csv(resolved, encoding=DEFAULT_ENCODING)


def validate_bracket_slots(bracket_df: pd.DataFrame) -> dict[str, Any]:
    """Validate bracket slot config."""
    required = ["round", "match_id", "slot_a", "slot_b", "winner_to_match_id", "bracket_side", "display_order", "source"]
    errors: list[str] = []
    missing = [column for column in required if column not in bracket_df.columns]
    if missing:
        errors.append("Missing columns: " + ", ".join(missing))
        return {"is_valid": False, "errors": errors, "warnings": [], "missing_columns": missing}
    if bracket_df["match_id"].duplicated().any():
        errors.append("match_id values must be unique.")
    if bracket_df[["round", "match_id", "slot_a", "slot_b"]].isna().any().any():
        errors.append("round, match_id, slot_a and slot_b cannot be null.")
    invalid_rounds = sorted(set(bracket_df["round"]) - set(VALID_ROUNDS))
    if invalid_rounds:
        errors.append("Invalid rounds: " + ", ".join(invalid_rounds))
    ids = set(bracket_df["match_id"])
    winners = set(bracket_df["winner_to_match_id"].dropna())
    invalid_targets = sorted(target for target in winners if str(target) and target not in ids)
    if invalid_targets:
        errors.append("Invalid winner_to_match_id: " + ", ".join(invalid_targets))
    return {"is_valid": len(errors) == 0, "errors": errors, "warnings": [], "missing_columns": missing}


def resolve_bracket_slots(
    bracket_df: pd.DataFrame,
    group_standings: pd.DataFrame,
    third_place_table: pd.DataFrame,
) -> pd.DataFrame:
    """Resolve Round of 32 bracket slots from group standings and best thirds."""
    resolved = bracket_df.copy().sort_values("display_order")
    slot_lookup = _slot_lookup(group_standings, third_place_table)
    resolved["team_a"] = resolved["slot_a"].map(lambda slot: slot_lookup.get(str(slot)))
    resolved["team_b"] = resolved["slot_b"].map(lambda slot: slot_lookup.get(str(slot)))
    resolved["slot_a_label"] = resolved["slot_a"].map(_slot_label)
    resolved["slot_b_label"] = resolved["slot_b"].map(_slot_label)
    return resolved


def simulate_knockout_bracket(
    resolved_bracket_df: pd.DataFrame,
    model_version: str = "ensemble_v3",
    random_seed: int | None = None,
    poisson_model: Any | None = None,
) -> dict[str, Any]:
    """Simulate knockout rounds from resolved bracket config."""
    model = poisson_model or _load_poisson_model(model_version)
    rng = np.random.default_rng(random_seed)
    winner_by_match: dict[str, str] = {}
    loser_by_match: dict[str, str] = {}
    output: dict[str, list[dict[str, Any]]] = {value: [] for value in ROUND_OUTPUT_KEYS.values()}
    champion_path: list[dict[str, Any]] = []

    for round_name in VALID_ROUNDS:
        round_df = resolved_bracket_df[resolved_bracket_df["round"] == round_name].sort_values("display_order")
        for row in round_df.itertuples(index=False):
            team_a = _resolve_team(row.team_a, row.slot_a, winner_by_match)
            team_b = _resolve_team(row.team_b, row.slot_b, winner_by_match)
            if not team_a or not team_b:
                continue
            match = _simulate_knockout_match(
                model,
                team_a,
                team_b,
                match_id=row.match_id,
                round_name=round_name,
                random_seed=int(rng.integers(0, 2**31 - 1)),
            )
            winner_by_match[row.match_id] = match["winner"]
            loser_by_match[row.match_id] = match["loser"]
            output[ROUND_OUTPUT_KEYS[round_name]].append(match)

    final_matches = output["final"]
    champion = final_matches[-1]["winner"] if final_matches else None
    runner_up = final_matches[-1]["loser"] if final_matches else None
    if champion:
        for round_matches in output.values():
            champion_path.extend([match for match in round_matches if match["winner"] == champion])
    return {
        **output,
        "champion": champion,
        "runner_up": runner_up,
        "champion_path": champion_path,
        "bracket_note": "Bracket approximation from local slot config; no official complete fixture bracket is hardcoded in UI.",
    }


def _slot_lookup(group_standings: pd.DataFrame, third_place_table: pd.DataFrame) -> dict[str, str]:
    lookup: dict[str, str] = {}
    standings = group_standings.copy()
    standings["group_letter"] = standings["group_name"].astype(str).str.replace("Group ", "", regex=False)
    for row in standings.itertuples(index=False):
        if int(row.group_position) in (1, 2):
            lookup[f"{int(row.group_position)}{row.group_letter}"] = row.team_name
    thirds = third_place_table.copy().sort_values("third_place_rank")
    for row in thirds.itertuples(index=False):
        lookup[f"3{row.group_name.replace('Group ', '')}"] = row.team_name
        lookup[f"3BEST{int(row.third_place_rank)}"] = row.team_name
    return lookup


def _slot_label(slot: object) -> str:
    text = str(slot)
    if text.startswith("W_"):
        return "Ganador " + text.replace("W_", "").replace("_", " ")
    if text.startswith("3BEST"):
        return "Mejor tercero #" + text.replace("3BEST", "")
    if len(text) >= 2 and text[0] in {"1", "2", "3"}:
        place = {"1": "Ganador", "2": "Segundo", "3": "Tercero"}[text[0]]
        return f"{place} Grupo {text[1:]}"
    return text


def _resolve_team(team: object, slot: object, winners: dict[str, str]) -> str | None:
    if isinstance(slot, str) and slot.startswith("W_"):
        return winners.get(slot.replace("W_", ""))
    if team is None or pd.isna(team):
        return None
    return str(team)


def _simulate_knockout_match(model, team_a: str, team_b: str, match_id: str, round_name: str, random_seed: int) -> dict[str, Any]:
    probabilities = model.predict(team_a, team_b)
    matrix = model.predict_score_matrix(team_a, team_b).copy()
    rng = np.random.default_rng(random_seed)
    weights = matrix["probability"].to_numpy(dtype=float)
    weights = weights / weights.sum() if weights.sum() else np.full(len(matrix), 1 / len(matrix))
    sampled = matrix.iloc[int(rng.choice(len(matrix), p=weights))]
    goals_a = int(sampled["team_a_goals"])
    goals_b = int(sampled["team_b_goals"])
    if goals_a > goals_b:
        winner = probabilities["team_a"]
        loser = probabilities["team_b"]
        decided_by = "regular_time"
    elif goals_b > goals_a:
        winner = probabilities["team_b"]
        loser = probabilities["team_a"]
        decided_by = "regular_time"
    else:
        p_a = probabilities["prob_team_a_win"] / max(probabilities["prob_team_a_win"] + probabilities["prob_team_b_win"], 0.0001)
        winner = probabilities["team_a"] if rng.random() < p_a else probabilities["team_b"]
        loser = probabilities["team_b"] if winner == probabilities["team_a"] else probabilities["team_a"]
        decided_by = "extra_time_or_penalties"
    return {
        "round": round_name,
        "round_name": round_name,
        "match_id": match_id,
        "team_a": probabilities["team_a"],
        "team_b": probabilities["team_b"],
        "team_a_goals": goals_a,
        "team_b_goals": goals_b,
        "winner": winner,
        "loser": loser,
        "decided_by": decided_by,
        "team_a_win_probability": probabilities["prob_team_a_win"],
        "team_b_win_probability": probabilities["prob_team_b_win"],
        "draw_probability": probabilities["prob_draw"],
        "expected_goals_team_a": probabilities["expected_goals_team_a"],
        "expected_goals_team_b": probabilities["expected_goals_team_b"],
    }


def _load_poisson_model(model_version: str):
    from backend.services.model_service import get_poisson_model

    return get_poisson_model(model_version)
