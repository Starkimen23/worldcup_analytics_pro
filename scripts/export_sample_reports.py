"""Export sample CSV, Excel, and JSON reports from existing project outputs."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.services.ranking_service import get_model_rankings  # noqa: E402
from backend.services.simulation_service import (  # noqa: E402
    predict_match,
    simulate_match,
    simulate_world_cup_2026_sample,
)
from src.paths import ensure_directories  # noqa: E402
from src.reporting.exporters import export_report_bundle  # noqa: E402
from src.reporting.report_builders import (  # noqa: E402
    build_match_prediction_report,
    build_match_simulation_report,
    build_rankings_report,
    build_world_cup_simulation_report,
)


def main() -> int:
    ensure_directories()
    generated_paths = []

    rankings = get_model_rankings(limit=25, eligible_only=True)
    rankings_df, rankings_metadata = build_rankings_report(rankings)
    generated_paths.extend(
        export_report_bundle(
            "sample_rankings_report",
            {"rankings": rankings_df},
            rankings_metadata,
        ).values()
    )

    prediction = predict_match("Brazil", "Germany")
    prediction_df, prediction_metadata = build_match_prediction_report(prediction)
    generated_paths.extend(
        export_report_bundle(
            "sample_brazil_vs_germany_prediction",
            {"prediction": prediction_df},
            prediction_metadata,
        ).values()
    )

    simulation = simulate_match(
        "Brazil",
        "Germany",
        n_simulations=1000,
        random_seed=42,
    )
    simulation_tables, simulation_metadata = build_match_simulation_report(simulation)
    generated_paths.extend(
        export_report_bundle(
            "sample_brazil_vs_germany_match_simulation",
            simulation_tables,
            simulation_metadata,
        ).values()
    )

    world_cup_summary = simulate_world_cup_2026_sample(
        n_tournaments=20,
        n_match_simulations=100,
        random_seed=42,
    )
    world_cup_tables, world_cup_metadata = build_world_cup_simulation_report(world_cup_summary)
    generated_paths.extend(
        export_report_bundle(
            "sample_world_cup_2026_simulation",
            world_cup_tables,
            world_cup_metadata,
        ).values()
    )

    print("Sample reports exported:")
    for path in generated_paths:
        print(f"  {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
