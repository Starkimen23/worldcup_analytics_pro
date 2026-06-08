"""Rebuild FIFA-dominant model v3 and write beta diagnostics."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.diagnose_matchup import diagnose_matchup  # noqa: E402
from scripts.diagnose_team_rating import diagnose_team_rating  # noqa: E402
from src.config import DEFAULT_ENCODING  # noqa: E402
from src.paths import PROCESSED_DATA_DIR  # noqa: E402

TEAMS_TO_DIAGNOSE = [
    "Spain",
    "France",
    "Argentina",
    "England",
    "Brazil",
    "Portugal",
    "Netherlands",
    "Germany",
]

MATCHUPS_TO_DIAGNOSE = [
    ("France", "DR Congo"),
    ("Portugal", "Algeria"),
    ("Spain", "New Zealand"),
    ("England", "Austria"),
]


def rebuild_model_v3_and_validate() -> dict:
    """Run the V3 build script and save diagnostics in processed data."""
    diagnostics_dir = PROCESSED_DATA_DIR / "diagnostics"
    diagnostics_dir.mkdir(parents=True, exist_ok=True)

    build_command = [sys.executable, str(PROJECT_ROOT / "scripts" / "build_team_model_ratings_v3.py")]
    build_result = subprocess.run(build_command, cwd=PROJECT_ROOT, capture_output=True, text=True, check=True)

    ratings_path = PROCESSED_DATA_DIR / "ratings" / "team_model_ratings_v3.csv"
    ratings = pd.read_csv(ratings_path, encoding=DEFAULT_ENCODING)
    top_20 = ratings.head(20)
    top_20_path = diagnostics_dir / "model_v3_top_20.csv"
    top_20.to_csv(top_20_path, index=False, encoding=DEFAULT_ENCODING)

    team_diagnostics = {team: diagnose_team_rating(team) for team in TEAMS_TO_DIAGNOSE}
    team_diagnostics_path = diagnostics_dir / "model_v3_team_diagnostics.json"
    team_diagnostics_path.write_text(json.dumps(team_diagnostics, indent=2, ensure_ascii=False), encoding=DEFAULT_ENCODING)

    matchup_diagnostics = {
        f"{team_a} vs {team_b}": diagnose_matchup(team_a, team_b)
        for team_a, team_b in MATCHUPS_TO_DIAGNOSE
    }
    matchup_diagnostics_path = diagnostics_dir / "model_v3_matchup_diagnostics.json"
    matchup_diagnostics_path.write_text(
        json.dumps(matchup_diagnostics, indent=2, ensure_ascii=False),
        encoding=DEFAULT_ENCODING,
    )

    return {
        "build_stdout": build_result.stdout,
        "ratings_path": str(ratings_path),
        "top_20_path": str(top_20_path),
        "team_diagnostics_path": str(team_diagnostics_path),
        "matchup_diagnostics_path": str(matchup_diagnostics_path),
        "top_20": top_20[
            [
                "team_name",
                "model_score_v3_rank",
                "model_score_v3",
                "fifa_rank",
                "fifa_points",
                "fifa_component",
                "supporting_data_component",
                "model_score_v3_status",
            ]
        ].to_dict("records"),
    }


def main() -> None:
    report = rebuild_model_v3_and_validate()
    print(report["build_stdout"].strip())
    print("\nTop 20 model_score_v3:")
    for row in report["top_20"]:
        print(
            f"{row['model_score_v3_rank']:>2}. {row['team_name']}: "
            f"{row['model_score_v3']} | FIFA #{row.get('fifa_rank')} | status={row['model_score_v3_status']}"
        )
    print("\nDiagnostics saved:")
    print(report["top_20_path"])
    print(report["team_diagnostics_path"])
    print(report["matchup_diagnostics_path"])


if __name__ == "__main__":
    main()
