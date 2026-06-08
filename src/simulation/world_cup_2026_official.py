"""Official WC2026 simulator with explicit group matches and bracket flow."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
import time
from typing import Any

import pandas as pd

from src.simulation.high_performance_monte_carlo import run_tournament_monte_carlo_batched
from src.simulation.wc2026_bracket import (
    load_bracket_slots,
    resolve_bracket_slots,
    simulate_knockout_bracket,
)
from src.simulation.wc2026_group_stage import (
    generate_group_matches,
    simulate_group_stage_once,
)
from src.wc2026_official_data import load_official_groups


class OfficialWorldCup2026Simulator:
    """Simulate official WC2026 groups with explicit matches and bracket config."""

    def __init__(self, match_simulator, random_seed: int = 42) -> None:
        self.match_simulator = match_simulator
        self.random_seed = random_seed
        self.poisson_model = match_simulator.poisson_model

    def load_official_groups(self) -> pd.DataFrame:
        """Load official WC2026 groups."""
        return load_official_groups()

    def generate_group_matches(self) -> pd.DataFrame:
        """Return the unsimulated 72 group-stage fixtures."""
        return generate_group_matches(self.load_official_groups())

    def simulate_tournament_once(self, teams_df: pd.DataFrame | None = None) -> dict[str, Any]:
        """Run one complete tournament from group stage through the final."""
        groups_df = teams_df.copy() if teams_df is not None else self.load_official_groups()
        return simulate_official_world_cup_once(
            model_version=self.poisson_model.model_version,
            random_seed=self.random_seed,
            groups_df=groups_df,
            poisson_model=self.poisson_model,
        )

    def simulate_tournament_many(
        self,
        n_tournaments: int = 100,
        n_match_simulations: int = 1000,
        batch_size: int = 500,
        performance_backend: str = "auto",
        teams_df: pd.DataFrame | None = None,
    ) -> tuple[pd.DataFrame, dict[str, Any]]:
        """Run multiple official simulations and return run records plus summary."""
        groups_df = teams_df.copy() if teams_df is not None else self.load_official_groups()
        summary = simulate_official_world_cup_monte_carlo(
            n_tournaments=n_tournaments,
            n_match_simulations=n_match_simulations,
            model_version=self.poisson_model.model_version,
            random_seed=self.random_seed,
            groups_df=groups_df,
            poisson_model=self.poisson_model,
            batch_size=batch_size,
            performance_backend=performance_backend,
        )
        runs_df = pd.DataFrame()
        return runs_df, summary


def simulate_official_world_cup_once(
    model_version: str = "ensemble_v3",
    random_seed: int | None = None,
    groups_df: pd.DataFrame | None = None,
    bracket_df: pd.DataFrame | None = None,
    poisson_model: Any | None = None,
) -> dict[str, Any]:
    """Simulate one official WC2026 tournament with full breakdown."""
    groups = groups_df.copy() if groups_df is not None else load_official_groups()
    bracket = bracket_df.copy() if bracket_df is not None else load_bracket_slots()
    start = time.perf_counter()
    group_start = time.perf_counter()
    group_stage = simulate_group_stage_once(
        groups,
        model_version=model_version,
        random_seed=random_seed,
        poisson_model=poisson_model,
    )
    group_elapsed = time.perf_counter() - group_start
    bracket_start = time.perf_counter()
    resolved_bracket = resolve_bracket_slots(
        bracket,
        group_stage["group_standings"],
        group_stage["third_place_table"],
    )
    knockout = simulate_knockout_bracket(
        resolved_bracket,
        model_version=model_version,
        random_seed=random_seed,
        poisson_model=poisson_model,
    )
    bracket_elapsed = time.perf_counter() - bracket_start
    round_of_32_teams = group_stage["qualified_teams"]["team_name"].tolist()
    result = {
        "groups": groups,
        "group_matches": group_stage["group_matches"],
        "group_results": group_stage["group_matches"],
        "group_standings": group_stage["group_standings"],
        "third_place_table": group_stage["third_place_table"],
        "third_place_ranking": group_stage["third_place_table"],
        "qualified_teams": group_stage["qualified_teams"],
        "eliminated_teams": group_stage["eliminated_teams"],
        "resolved_bracket": resolved_bracket,
        "round_of_32": pd.DataFrame(knockout["round_of_32"]),
        "round_of_16": pd.DataFrame(knockout["round_of_16"]),
        "quarterfinals": pd.DataFrame(knockout["quarterfinals"]),
        "semifinals": pd.DataFrame(knockout["semifinals"]),
        "final": pd.DataFrame(knockout["final"]),
        "knockout_results": _concat_rounds(knockout),
        "champion": knockout["champion"],
        "runner_up": knockout["runner_up"],
        "champion_path": knockout["champion_path"],
        "round_of_32_teams": round_of_32_teams,
        "round_of_16_teams": [match["winner"] for match in knockout["round_of_32"]],
        "quarterfinalists": [match["winner"] for match in knockout["round_of_16"]],
        "semifinalists": [match["winner"] for match in knockout["quarterfinals"]],
        "finalists": [knockout["champion"], knockout["runner_up"]],
        "tournament_summary": {
            "champion": knockout["champion"],
            "runner_up": knockout["runner_up"],
            "model_version": model_version,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "bracket_note": knockout["bracket_note"],
        },
        "runtime_stats": {
            "group_stage_seconds": round(group_elapsed, 6),
            "bracket_seconds": round(bracket_elapsed, 6),
            "elapsed_seconds": round(time.perf_counter() - start, 6),
        },
    }
    return result


def simulate_official_world_cup_monte_carlo(
    n_tournaments: int = 100,
    n_match_simulations: int = 500,
    model_version: str = "ensemble_v3",
    random_seed: int | None = 42,
    groups_df: pd.DataFrame | None = None,
    poisson_model: Any | None = None,
    batch_size: int = 500,
    performance_backend: str = "auto",
) -> dict[str, Any]:
    """Run Monte Carlo over full official tournaments and aggregate probabilities."""
    groups = groups_df.copy() if groups_df is not None else load_official_groups()
    base_seed = random_seed if random_seed is not None else 42

    def simulator_fn(random_seed: int) -> dict[str, Any]:
        return simulate_official_world_cup_once(
            model_version=model_version,
            random_seed=random_seed,
            groups_df=groups,
            poisson_model=poisson_model,
        )

    summary = run_tournament_monte_carlo_batched(
        simulator_fn=simulator_fn,
        n_tournaments=n_tournaments,
        batch_size=batch_size,
        model_version=model_version,
        random_seed=base_seed,
        performance_backend=performance_backend,
        n_match_simulations=n_match_simulations,
    )
    summary["model_version"] = model_version
    summary["generated_at"] = datetime.now(timezone.utc).isoformat()
    summary["bracket_note"] = "Bracket approximation from local slot config; official complete fixture bracket is not hardcoded."
    summary["disclaimer"] = "Simulacion probabilistica con grupos oficiales cargados localmente; no garantiza resultados deportivos."
    return summary


def _serialize_tournament(result: dict[str, Any]) -> dict[str, Any]:
    return {
        "groups": _records(result["groups"]),
        "group_matches": _records(result["group_matches"]),
        "group_standings": _records(result["group_standings"]),
        "third_place_table": _records(result["third_place_table"]),
        "qualified_teams": _records(result["qualified_teams"]),
        "eliminated_teams": _records(result["eliminated_teams"]),
        "round_of_32": _records(result["round_of_32"]),
        "round_of_16": _records(result["round_of_16"]),
        "quarterfinals": _records(result["quarterfinals"]),
        "semifinals": _records(result["semifinals"]),
        "final": _records(result["final"]),
        "champion": result["champion"],
        "runner_up": result["runner_up"],
        "champion_path": result["champion_path"],
        "tournament_summary": result["tournament_summary"],
    }


def _records(df: pd.DataFrame) -> list[dict[str, Any]]:
    if df is None or df.empty:
        return []
    return df.where(pd.notna(df), None).to_dict("records")


def _concat_rounds(knockout: dict[str, Any]) -> pd.DataFrame:
    frames = [
        pd.DataFrame(knockout["round_of_32"]),
        pd.DataFrame(knockout["round_of_16"]),
        pd.DataFrame(knockout["quarterfinals"]),
        pd.DataFrame(knockout["semifinals"]),
        pd.DataFrame(knockout["final"]),
    ]
    return pd.concat(frames, ignore_index=True, sort=False)


def _teams_from_round(round_df: pd.DataFrame) -> list[str]:
    if round_df.empty:
        return []
    return sorted(set(round_df["team_a"].tolist() + round_df["team_b"].tolist()))


def _probs(counter: Counter[str], denominator: int) -> dict[str, float]:
    return {
        key: round(value / denominator, 4)
        for key, value in sorted(counter.items(), key=lambda item: (-item[1], item[0]))
    }
