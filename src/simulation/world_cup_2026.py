"""World Cup 2026 48-team format engine for sample scenarios."""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.config import DEFAULT_ENCODING

REQUIRED_COLUMNS = [
    "tournament_id",
    "tournament_name",
    "group_name",
    "team_name",
]

GROUP_FIXTURE_COLUMNS = [
    "match_id",
    "tournament_name",
    "stage_name",
    "group_name",
    "team_a",
    "team_b",
    "neutral_site",
]

GROUP_RESULT_COLUMNS = [
    "match_id",
    "group_name",
    "team_a",
    "team_b",
    "team_a_goals",
    "team_b_goals",
    "result",
    "winner",
    "points_team_a",
    "points_team_b",
]

STANDINGS_COLUMNS = [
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
    "group_rank",
]

KNOCKOUT_ROUNDS = [
    ("Round of 16", "R16"),
    ("Quarter-finals", "QF"),
    ("Semi-finals", "SF"),
    ("Final", "F"),
]


class WorldCup2026Simulator:
    """Simulate the 48-team World Cup 2026 format with simplified bracket rules."""

    def __init__(self, match_simulator, random_seed: int = 42) -> None:
        self.match_simulator = match_simulator
        self.random_seed = random_seed
        self.rng = np.random.default_rng(random_seed)
        self._match_simulation_cache: dict[tuple[str, str], pd.DataFrame] = {}

    def load_teams(self, tournament_path: Path) -> pd.DataFrame:
        """Load 48-team scenario CSV."""
        if not tournament_path.exists():
            raise FileNotFoundError(f"Tournament teams file not found: {tournament_path}")

        return pd.read_csv(tournament_path, encoding=DEFAULT_ENCODING)

    def validate_48_team_format(self, teams_df: pd.DataFrame) -> dict:
        """Validate 48 teams, 12 groups, and 4 teams per group."""
        missing_columns = [
            column for column in REQUIRED_COLUMNS if column not in teams_df.columns
        ]
        warnings: list[str] = []
        teams_per_group: dict[str, int] = {}
        team_count = int(len(teams_df)) if "team_name" in teams_df.columns else 0
        group_count = (
            int(teams_df["group_name"].nunique()) if "group_name" in teams_df.columns else 0
        )

        if "team_name" in teams_df.columns and teams_df["team_name"].isna().any():
            warnings.append("Column team_name contains missing values.")
        if "group_name" in teams_df.columns and teams_df["group_name"].isna().any():
            warnings.append("Column group_name contains missing values.")
        if "team_name" in teams_df.columns and teams_df["team_name"].duplicated().any():
            warnings.append("Team names contain duplicates.")

        if not missing_columns:
            teams_per_group = {
                str(group_name): int(count)
                for group_name, count in teams_df.groupby("group_name")[
                    "team_name"
                ].count().items()
            }
            if team_count != 48:
                warnings.append("World Cup 2026 format requires exactly 48 teams.")
            if group_count != 12:
                warnings.append("World Cup 2026 format requires exactly 12 groups.")
            if any(count != 4 for count in teams_per_group.values()):
                warnings.append("Each group must contain exactly 4 teams.")

        return {
            "is_valid": (
                len(missing_columns) == 0
                and team_count == 48
                and group_count == 12
                and bool(teams_per_group)
                and all(count == 4 for count in teams_per_group.values())
            ),
            "team_count": team_count,
            "group_count": group_count,
            "teams_per_group": teams_per_group,
            "missing_columns": missing_columns,
            "warnings": warnings,
        }

    def generate_group_stage_fixtures(self, teams_df: pd.DataFrame) -> pd.DataFrame:
        """Generate all group-stage round-robin fixtures: 6 matches per group."""
        records: list[dict[str, Any]] = []
        tournament_name = _first_value(teams_df, "tournament_name")

        for group_name, group_df in teams_df.groupby("group_name", sort=True):
            sorted_group = group_df.copy()
            if "seed" in sorted_group.columns:
                sorted_group = sorted_group.sort_values(["seed", "team_name"])
            else:
                sorted_group = sorted_group.sort_values("team_name")

            group_code = _group_code(group_name)
            for fixture_number, (team_a, team_b) in enumerate(
                combinations(sorted_group["team_name"].tolist(), 2),
                start=1,
            ):
                records.append(
                    {
                        "match_id": f"GS_{group_code}_{fixture_number:02d}",
                        "tournament_name": tournament_name,
                        "stage_name": "Group Stage",
                        "group_name": group_name,
                        "team_a": team_a,
                        "team_b": team_b,
                        "neutral_site": True,
                    }
                )

        return pd.DataFrame(records, columns=GROUP_FIXTURE_COLUMNS)

    def simulate_group_stage(
        self,
        teams_df: pd.DataFrame,
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Simulate group-stage fixtures and standings."""
        fixtures = self.generate_group_stage_fixtures(teams_df)
        records = []
        for fixture in fixtures.itertuples(index=False):
            simulated = self._sample_match_score(fixture.team_a, fixture.team_b)
            points_team_a, points_team_b, winner = _points_and_winner(
                fixture.team_a,
                fixture.team_b,
                simulated["team_a_goals"],
                simulated["team_b_goals"],
            )
            records.append(
                {
                    "match_id": fixture.match_id,
                    "group_name": fixture.group_name,
                    "team_a": fixture.team_a,
                    "team_b": fixture.team_b,
                    "team_a_goals": simulated["team_a_goals"],
                    "team_b_goals": simulated["team_b_goals"],
                    "result": simulated["result"],
                    "winner": winner,
                    "points_team_a": points_team_a,
                    "points_team_b": points_team_b,
                }
            )

        group_results = pd.DataFrame(records, columns=GROUP_RESULT_COLUMNS)
        standings = self.build_group_standings(group_results)
        return group_results, standings

    def build_group_standings(self, group_results_df: pd.DataFrame) -> pd.DataFrame:
        """Build standings with simplified points/GD/GF/team-name tie-breakers."""
        if group_results_df.empty:
            return pd.DataFrame(columns=STANDINGS_COLUMNS)

        team_records: list[dict[str, Any]] = []
        for row in group_results_df.itertuples(index=False):
            team_records.append(
                _team_match_record(
                    row.group_name,
                    row.team_a,
                    row.team_a_goals,
                    row.team_b_goals,
                    row.points_team_a,
                )
            )
            team_records.append(
                _team_match_record(
                    row.group_name,
                    row.team_b,
                    row.team_b_goals,
                    row.team_a_goals,
                    row.points_team_b,
                )
            )

        match_records = pd.DataFrame(team_records)
        standings = (
            match_records.groupby(["group_name", "team_name"], as_index=False)
            .agg(
                played=("played", "sum"),
                wins=("wins", "sum"),
                draws=("draws", "sum"),
                losses=("losses", "sum"),
                goals_for=("goals_for", "sum"),
                goals_against=("goals_against", "sum"),
                points=("points", "sum"),
            )
        )
        standings["goal_difference"] = (
            standings["goals_for"] - standings["goals_against"]
        )
        standings = standings.sort_values(
            ["group_name", "points", "goal_difference", "goals_for", "team_name"],
            ascending=[True, False, False, False, True],
        ).reset_index(drop=True)
        standings["group_rank"] = standings.groupby("group_name").cumcount() + 1
        return standings[STANDINGS_COLUMNS]

    def rank_third_placed_teams(self, standings_df: pd.DataFrame) -> pd.DataFrame:
        """Rank all 12 third-place teams by simplified performance rules."""
        standings = _ensure_group_rank(standings_df)
        third_placed = standings[standings["group_rank"] == 3].copy()
        return third_placed.sort_values(
            ["points", "goal_difference", "goals_for", "team_name"],
            ascending=[False, False, False, True],
        ).reset_index(drop=True)

    def select_round_of_32_qualifiers(self, standings_df: pd.DataFrame) -> pd.DataFrame:
        """Select top 2 per group plus the best 8 third-place teams."""
        standings = _ensure_group_rank(standings_df)
        top_two = standings[standings["group_rank"] <= 2].copy()
        top_two["qualification_type"] = "group_top_2"
        best_thirds = self.rank_third_placed_teams(standings).head(8).copy()
        best_thirds["qualification_type"] = "best_third"
        qualifiers = pd.concat([top_two, best_thirds], ignore_index=True)
        return qualifiers.sort_values(
            ["group_rank", "points", "goal_difference", "goals_for", "team_name"],
            ascending=[True, False, False, False, True],
        ).reset_index(drop=True)

    def build_round_of_32_pairings(self, qualifiers_df: pd.DataFrame) -> pd.DataFrame:
        """Create a simplified Round of 32 bracket, avoiding same-group pairs when possible."""
        seeded = qualifiers_df.sort_values(
            ["group_rank", "points", "goal_difference", "goals_for", "team_name"],
            ascending=[True, False, False, False, True],
        ).reset_index(drop=True)
        remaining = seeded.to_dict("records")
        pairings: list[dict[str, Any]] = []

        for match_number in range(1, 17):
            team_a = remaining.pop(0)
            opponent_index = _find_opponent_index(remaining, team_a["group_name"])
            team_b = remaining.pop(opponent_index)
            pairings.append(
                {
                    "round_name": "Round of 32",
                    "match_id": f"R32_{match_number:02d}",
                    "team_a": team_a["team_name"],
                    "team_b": team_b["team_name"],
                }
            )

        return pd.DataFrame(pairings)

    def simulate_knockout_round(
        self,
        pairings_df: pd.DataFrame,
        round_name: str,
    ) -> tuple[pd.DataFrame, list[str]]:
        """Simulate one knockout round and resolve drawn matches by penalties."""
        records = []
        winners: list[str] = []
        for match_number, pairing in enumerate(pairings_df.itertuples(index=False), start=1):
            simulated = self._sample_match_score(pairing.team_a, pairing.team_b)
            knockout_result = self._resolve_knockout_result(
                pairing.team_a,
                pairing.team_b,
                simulated["team_a_goals"],
                simulated["team_b_goals"],
            )
            winners.append(knockout_result["winner"])
            records.append(
                {
                    "round_name": round_name,
                    "match_id": getattr(pairing, "match_id", f"{_round_code(round_name)}_{match_number:02d}"),
                    **knockout_result,
                }
            )

        return pd.DataFrame(records), winners

    def simulate_knockout_bracket(
        self,
        qualifiers_df: pd.DataFrame,
    ) -> tuple[pd.DataFrame, str]:
        """Simulate Round of 32 through Final with simplified sequential pairings."""
        all_results: list[pd.DataFrame] = []
        round_of_32_pairings = self.build_round_of_32_pairings(qualifiers_df)
        round_results, winners = self.simulate_knockout_round(
            round_of_32_pairings,
            "Round of 32",
        )
        all_results.append(round_results)

        for round_name, round_code in KNOCKOUT_ROUNDS:
            pairings = _pair_winners(winners, round_name, round_code)
            round_results, winners = self.simulate_knockout_round(pairings, round_name)
            all_results.append(round_results)

        knockout_results = pd.concat(all_results, ignore_index=True)
        champion = str(winners[0])
        return knockout_results, champion

    def simulate_tournament_once(self, teams_df: pd.DataFrame) -> dict:
        """Run one full 48-team sample tournament."""
        group_results, group_standings = self.simulate_group_stage(teams_df)
        qualifiers = self.select_round_of_32_qualifiers(group_standings)
        knockout_results, champion = self.simulate_knockout_bracket(qualifiers)
        final_row = knockout_results[knockout_results["round_name"] == "Final"].iloc[0]
        runner_up = _other_finalist(final_row, champion)

        return {
            "champion": champion,
            "runner_up": runner_up,
            "semifinalists": _round_winners(knockout_results, "Quarter-finals"),
            "quarterfinalists": _round_winners(knockout_results, "Round of 16"),
            "round_of_16_teams": _round_winners(knockout_results, "Round of 32"),
            "round_of_32_teams": qualifiers["team_name"].tolist(),
            "group_results": group_results,
            "group_standings": group_standings,
            "qualifiers": qualifiers,
            "knockout_results": knockout_results,
        }

    def simulate_tournament_many(
        self,
        teams_df: pd.DataFrame,
        n_tournaments: int = 1000,
    ) -> tuple[pd.DataFrame, dict]:
        """Run many 48-team format simulations and summarize advancement rates."""
        run_records: list[dict[str, Any]] = []
        champion_counts: Counter[str] = Counter()
        final_counts: Counter[str] = Counter()
        semifinal_counts: Counter[str] = Counter()
        quarterfinal_counts: Counter[str] = Counter()
        round_of_16_counts: Counter[str] = Counter()
        round_of_32_counts: Counter[str] = Counter()

        for run_id in range(1, n_tournaments + 1):
            result = self.simulate_tournament_once(teams_df)
            champion_counts.update([result["champion"]])
            final_counts.update([result["champion"], result["runner_up"]])
            semifinal_counts.update(result["semifinalists"])
            quarterfinal_counts.update(result["quarterfinalists"])
            round_of_16_counts.update(result["round_of_16_teams"])
            round_of_32_counts.update(result["round_of_32_teams"])
            run_records.append(
                {
                    "run_id": run_id,
                    "champion": result["champion"],
                    "runner_up": result["runner_up"],
                    "semifinalists": json.dumps(
                        result["semifinalists"],
                        ensure_ascii=False,
                    ),
                    "quarterfinalists": json.dumps(
                        result["quarterfinalists"],
                        ensure_ascii=False,
                    ),
                    "round_of_16_teams": json.dumps(
                        result["round_of_16_teams"],
                        ensure_ascii=False,
                    ),
                    "round_of_32_teams": json.dumps(
                        result["round_of_32_teams"],
                        ensure_ascii=False,
                    ),
                }
            )

        runs_df = pd.DataFrame(
            run_records,
            columns=[
                "run_id",
                "champion",
                "runner_up",
                "semifinalists",
                "quarterfinalists",
                "round_of_16_teams",
                "round_of_32_teams",
            ],
        )
        summary = {
            "n_tournaments": int(n_tournaments),
            "champion_probabilities": _counter_probabilities(
                champion_counts,
                n_tournaments,
            ),
            "final_appearance_probabilities": _counter_probabilities(
                final_counts,
                n_tournaments,
            ),
            "semifinal_appearance_probabilities": _counter_probabilities(
                semifinal_counts,
                n_tournaments,
            ),
            "quarterfinal_appearance_probabilities": _counter_probabilities(
                quarterfinal_counts,
                n_tournaments,
            ),
            "round_of_16_probabilities": _counter_probabilities(
                round_of_16_counts,
                n_tournaments,
            ),
            "round_of_32_probabilities": _counter_probabilities(
                round_of_32_counts,
                n_tournaments,
            ),
            "most_common_champion": champion_counts.most_common(1)[0][0]
            if champion_counts
            else None,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "disclaimer": (
                "Sample World Cup 2026 format simulation with simplified tie-breakers "
                "and simplified Round of 32 mapping. This is not an official FIFA "
                "fixture list, official bracket, or official forecast."
            ),
        }
        return runs_df, summary

    def _sample_match_score(self, team_a: str, team_b: str) -> dict:
        cache_key = (team_a, team_b)
        if cache_key not in self._match_simulation_cache:
            self._match_simulation_cache[cache_key] = self.match_simulator.simulate_match(
                team_a,
                team_b,
            )

        simulations = self._match_simulation_cache[cache_key]
        if simulations.empty:
            raise ValueError(f"No simulations generated for {team_a} vs {team_b}.")

        row_position = int(self.rng.integers(0, len(simulations)))
        row = simulations.iloc[row_position]
        return {
            "team_a_goals": int(row["team_a_goals"]),
            "team_b_goals": int(row["team_b_goals"]),
            "result": row["result"],
        }

    def _resolve_knockout_result(
        self,
        team_a: str,
        team_b: str,
        team_a_goals: int,
        team_b_goals: int,
    ) -> dict:
        if team_a_goals > team_b_goals:
            winner = team_a
            decided_by = "regular_time"
        elif team_b_goals > team_a_goals:
            winner = team_b
            decided_by = "regular_time"
        else:
            winner = team_a if self.rng.random() < 0.5 else team_b
            decided_by = "penalties"

        return {
            "team_a": team_a,
            "team_b": team_b,
            "team_a_goals": int(team_a_goals),
            "team_b_goals": int(team_b_goals),
            "winner": winner,
            "decided_by": decided_by,
        }


def _first_value(df: pd.DataFrame, column: str) -> Any:
    if column not in df.columns or df.empty:
        return None

    values = df[column].dropna()
    return values.iloc[0] if not values.empty else None


def _group_code(group_name: Any) -> str:
    text = str(group_name).replace("Group ", "").strip()
    return text.replace(" ", "_")


def _round_code(round_name: str) -> str:
    return (
        round_name.upper()
        .replace(" ", "_")
        .replace("-", "")
        .replace("FINALS", "F")
    )


def _points_and_winner(
    team_a: str,
    team_b: str,
    team_a_goals: int,
    team_b_goals: int,
) -> tuple[int, int, str | None]:
    if team_a_goals > team_b_goals:
        return 3, 0, team_a
    if team_a_goals < team_b_goals:
        return 0, 3, team_b
    return 1, 1, None


def _team_match_record(
    group_name: str,
    team_name: str,
    goals_for: int,
    goals_against: int,
    points: int,
) -> dict:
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
    }


def _ensure_group_rank(standings_df: pd.DataFrame) -> pd.DataFrame:
    standings = standings_df.copy()
    if "group_rank" not in standings.columns:
        standings = standings.sort_values(
            ["group_name", "points", "goal_difference", "goals_for", "team_name"],
            ascending=[True, False, False, False, True],
        ).reset_index(drop=True)
        standings["group_rank"] = standings.groupby("group_name").cumcount() + 1

    return standings


def _find_opponent_index(remaining: list[dict], group_name: str) -> int:
    for index in range(len(remaining) - 1, -1, -1):
        if remaining[index]["group_name"] != group_name:
            return index

    return len(remaining) - 1


def _pair_winners(winners: list[str], round_name: str, round_code: str) -> pd.DataFrame:
    if len(winners) % 2 != 0:
        raise ValueError(f"{round_name} requires an even number of teams.")

    records = []
    for index in range(0, len(winners), 2):
        match_number = (index // 2) + 1
        records.append(
            {
                "round_name": round_name,
                "match_id": f"{round_code}_{match_number:02d}",
                "team_a": winners[index],
                "team_b": winners[index + 1],
            }
        )

    return pd.DataFrame(records)


def _round_winners(knockout_results: pd.DataFrame, round_name: str) -> list[str]:
    return knockout_results.loc[
        knockout_results["round_name"] == round_name,
        "winner",
    ].tolist()


def _other_finalist(final_row: pd.Series, champion: str) -> str:
    return str(final_row["team_b"] if final_row["team_a"] == champion else final_row["team_a"])


def _counter_probabilities(counter: Counter[str], denominator: int) -> dict[str, float]:
    if denominator <= 0:
        return {}

    return {
        team_name: round(count / denominator, 4)
        for team_name, count in sorted(
            counter.items(),
            key=lambda item: (-item[1], item[0]),
        )
    }
