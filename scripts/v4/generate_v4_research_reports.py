"""Generate v4 governance, gap-analysis, feature-store and model-card docs."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import (  # noqa: E402
    DIAGNOSTICS_V4_DIR,
    DOCS_DIR,
    GLOBAL_DIAGNOSTICS_DIR,
    PROCESSED_V4_DIR,
    ensure_v4_dirs,
    md_table,
    read_csv_if_exists,
    rel,
    write_csv,
)

SOURCE_CATALOG_PATH = GLOBAL_DIAGNOSTICS_DIR / "v4_data_source_catalog.csv"
GAP_MATRIX_PATH = GLOBAL_DIAGNOSTICS_DIR / "v4_data_gap_matrix.csv"


SOURCE_ROWS = [
    {
        "source_name": "StatsBomb Open Data",
        "source_type": "event/xG open data",
        "url_or_location": "https://github.com/statsbomb/open-data",
        "license_or_terms_summary": "Free public open-data repo for research/genuine football analytics interest; attribution and StatsBomb logo requested when publishing.",
        "commercial_use_risk": "medium",
        "data_granularity": "competition, match, event, lineup, shot",
        "update_frequency": "irregular public open-data releases",
        "coverage": "selected competitions/seasons including covered men's World Cups; not full international football",
        "expected_features": "shot xG, events, player/team xG, lineup coverage",
        "acquisition_method": "existing local ingestion; no irresponsible scraping",
        "allowed_to_use": "yes_with_attribution",
        "allowed_for_production": "legal_review_required_for_commercial_claims",
        "allowed_for_backtest": "yes_when_asof_filtered_to_available_matches",
        "notes": "Current repo already uses it; preserve attribution and coverage flags.",
    },
    {
        "source_name": "API-Football / API-Sports",
        "source_type": "paid/API live and pre-match football feed",
        "url_or_location": "https://www.api-football.com/documentation",
        "license_or_terms_summary": "Requires API key/account and plan limits; docs warn to cache data and respect rate limits.",
        "commercial_use_risk": "low_to_medium_if_paid_plan_matches_use",
        "data_granularity": "fixtures, lineups, injuries, odds, events, statistics, standings",
        "update_frequency": "provider-dependent; safe design 3-4 refreshes/day pre-tournament, tighter only for live fixtures if plan allows",
        "coverage": "broad football coverage; WC/national-team coverage must be verified by endpoint/league id",
        "expected_features": "fixtures, availability, injuries, lineups, odds benchmark, live events",
        "acquisition_method": "budgeted API client using process env API_FOOTBALL_KEY; no key printing",
        "allowed_to_use": "yes_if_key_and_plan",
        "allowed_for_production": "yes_if_subscription_terms_allow",
        "allowed_for_backtest": "yes_only_for_historical_payloads_with_dates",
        "notes": "Missing key should write diagnostics, not fail destructively.",
    },
    {
        "source_name": "Football-Data.co.uk",
        "source_type": "results and odds CSV archive",
        "url_or_location": "https://www.football-data.co.uk/data",
        "license_or_terms_summary": "Free CSV/Excel results and betting odds archive; terms should be reviewed before commercial redistribution.",
        "commercial_use_risk": "medium",
        "data_granularity": "club match result and odds",
        "update_frequency": "at least twice weekly per site notes",
        "coverage": "mainly club leagues; limited direct national-team value",
        "expected_features": "market benchmark, closing odds sanity checks",
        "acquisition_method": "optional local/url CSV; no betting claims",
        "allowed_to_use": "research_benchmark_with_review",
        "allowed_for_production": "legal_review_required",
        "allowed_for_backtest": "benchmark_only_not_wc_team_training",
        "notes": "Useful to benchmark market calibration, not to train WC national-team strength directly.",
    },
    {
        "source_name": "martj42 international_results",
        "source_type": "men's international results open dataset",
        "url_or_location": "https://github.com/martj42/international_results",
        "license_or_terms_summary": "Kaggle/GitHub describe CC0 public domain dataset of men's full internationals.",
        "commercial_use_risk": "low",
        "data_granularity": "match result, tournament, city/country, neutral flag",
        "update_frequency": "community updates",
        "coverage": "men's full internationals 1872-present including friendlies/qualifiers/tournaments",
        "expected_features": "recent form, strength of schedule, dynamic Elo, rest days",
        "acquisition_method": "download raw CSV or provide local file; provenance metadata",
        "allowed_to_use": "yes",
        "allowed_for_production": "yes_with_source_review",
        "allowed_for_backtest": "yes",
        "notes": "Best candidate for v4 leakage-aware international form if local/network access is approved.",
    },
    {
        "source_name": "FIFA official rankings history",
        "source_type": "ranking snapshots",
        "url_or_location": "https://inside.fifa.com/fifa-world-ranking/men?view=history",
        "license_or_terms_summary": "Public official ranking history; automated extraction and commercial redistribution require ToS review.",
        "commercial_use_risk": "medium",
        "data_granularity": "ranking date, team, rank, points",
        "update_frequency": "FIFA ranking windows",
        "coverage": "men's national teams; historical periods available via FIFA UI or paid providers",
        "expected_features": "FIFA as-of rank/points, rank movement",
        "acquisition_method": "manual snapshots or licensed API/provider; no brittle scraping",
        "allowed_to_use": "manual_snapshot_or_licensed_api",
        "allowed_for_production": "legal_review_required",
        "allowed_for_backtest": "yes_if_snapshots_are_true_asof",
        "notes": "Current repo only has current snapshot, forecast-only for historical tests.",
    },
    {
        "source_name": "Dato-Futbol historical FIFA ranking",
        "source_type": "historical FIFA ranking CSV",
        "url_or_location": "https://github.com/Dato-Futbol/fifa-ranking",
        "license_or_terms_summary": "Public GitHub repo with ranking_fifa_historical.csv scraped from official FIFA website; repo does not provide a formal license file in the visible summary, so production use needs review.",
        "commercial_use_risk": "medium",
        "data_granularity": "ranking date, country, rank, points, confederation",
        "update_frequency": "community maintained; latest visible update Sept 2024",
        "coverage": "men's FIFA ranking history from Dec 1992 to Sept 2024",
        "expected_features": "FIFA rank/points as-of for historical backtests through maintained date",
        "acquisition_method": "public raw CSV download from GitHub",
        "allowed_to_use": "research_with_source_review",
        "allowed_for_production": "legal_review_required",
        "allowed_for_backtest": "yes_for_research_asof",
        "notes": "Used to improve v4 historical FIFA as-of coverage without scraping FIFA directly.",
    },
    {
        "source_name": "Transfermarkt open datasets (dcaribou)",
        "source_type": "market value and player dataset",
        "url_or_location": "https://github.com/dcaribou/transfermarkt-datasets",
        "license_or_terms_summary": "Repository lists CC0-1.0 and weekly refreshed structured datasets; avoid separate Transfermarkt web automation.",
        "commercial_use_risk": "low_to_medium_due_original_site_context",
        "data_granularity": "players, valuations, clubs, national teams, appearances",
        "update_frequency": "weekly project refresh",
        "coverage": "club and national-team linked player data; includes valuation records",
        "expected_features": "market value, squad depth, star dependency, historical valuation as-of if dates are present",
        "acquisition_method": "existing open dataset ingestion only",
        "allowed_to_use": "yes_with_review",
        "allowed_for_production": "yes_with_legal_review",
        "allowed_for_backtest": "yes_only_when_valuation_dates_are_asof",
        "notes": "Current snapshots are forecast-only for backtesting unless valuation dates are joined as-of.",
    },
    {
        "source_name": "Open-Meteo",
        "source_type": "weather API",
        "url_or_location": "https://open-meteo.com/en/terms",
        "license_or_terms_summary": "Free API is non-commercial with call limits; paid API grants commercial use license. Data terms include CC-BY attribution.",
        "commercial_use_risk": "medium_if_free_tier_used_commercially",
        "data_granularity": "hourly weather forecast/historical weather by coordinate",
        "update_frequency": "continuous forecast/historical API",
        "coverage": "global weather by coordinates; venue geocoding required",
        "expected_features": "temperature, humidity, heat stress proxy, forecast/historical weather",
        "acquisition_method": "API after commercial plan decision; no current production use",
        "allowed_to_use": "prototype_noncommercial_or_paid_commercial",
        "allowed_for_production": "paid_plan_required_for_commercial_app",
        "allowed_for_backtest": "yes_if_historical_weather_endpoint/licence_used",
        "notes": "Do not use free non-commercial tier for paid Draft Analytica product.",
    },
    {
        "source_name": "FIFA WC2026 venues and schedule",
        "source_type": "official tournament configuration",
        "url_or_location": "https://www.fifa.com/en/tournaments/mens/worldcup/canadamexicousa2026",
        "license_or_terms_summary": "Official public fixture/venue information; reuse/redistribution should cite source and respect FIFA terms.",
        "commercial_use_risk": "medium",
        "data_granularity": "fixture, venue, host city",
        "update_frequency": "official schedule updates",
        "coverage": "WC2026 venues, groups, fixtures",
        "expected_features": "venue, host advantage, rest days, travel proxy once schedule/geocode exists",
        "acquisition_method": "local official CSV/manual verified updates",
        "allowed_to_use": "yes_for_reference_with_citation",
        "allowed_for_production": "legal_review_required_for_redistribution",
        "allowed_for_backtest": "not_historical_training_source",
        "notes": "Existing group/bracket local files are treated as configuration.",
    },
]

GAP_ROWS = [
    ["recent national-team form", "high", "partial_local_worldcup_only", "martj42 international_results", "low", "medium", "high", "P0"],
    ["strength of schedule", "high", "partial_local_worldcup_only", "martj42 + dynamic Elo", "low", "medium", "high", "P0"],
    ["FIFA rankings historical as-of", "high", "partial_historical_1992_2024_ingested", "Dato-Futbol / FIFA official history or licensed API", "medium", "high", "high", "P0"],
    ["dynamic full international Elo", "high", "scaffold_built", "martj42 international_results", "low", "medium", "high", "P0"],
    ["fixtures outside World Cups", "high", "missing_complete_source", "martj42 international_results", "low", "medium", "high", "P0"],
    ["qualifiers and continental tournaments", "high", "missing_complete_source", "martj42 / API-Football", "low_to_medium", "medium", "high", "P0"],
    ["injuries/suspensions", "medium_high", "api_key_required", "API-Football", "low_if_plan", "medium", "medium", "P1"],
    ["final squad/current squad", "high", "partial_current_snapshot", "API-Football / Transfermarkt open", "medium", "medium", "high_forecast", "P1"],
    ["probable XI/confirmed lineups", "medium_high", "api_key_required", "API-Football lineups", "low_if_plan", "medium", "medium_live", "P1"],
    ["market odds benchmark", "medium", "not_configured", "Football-Data.co.uk / odds API", "medium", "medium", "medium", "P2"],
    ["venue/home advantage", "medium", "venue_seed_only", "FIFA schedule + verified geocoding", "medium", "medium", "medium", "P1"],
    ["travel/distance", "medium", "pending_schedule_geocode", "FIFA schedule + geocoder", "medium", "medium", "medium", "P2"],
    ["rest days", "medium_high", "pending_schedule_dates", "FIFA schedule", "medium", "low", "medium", "P1"],
    ["weather/climate/altitude", "medium", "pending_provider", "Open-Meteo paid/commercial or licensed weather", "medium", "medium", "medium", "P2"],
    ["referee", "low_medium", "missing", "API-Football if covered", "low_if_plan", "medium", "low", "P3"],
    ["penalty shootout tendency", "medium", "partial_worldcup", "historical shootouts + martj42 shootouts", "low", "low", "medium", "P2"],
    ["confederation strength", "medium", "partial", "dynamic Elo by confederation", "low", "low", "medium", "P2"],
    ["player availability", "high_forecast", "api_key_required", "API-Football injuries/lineups", "low_if_plan", "medium", "high_forecast", "P1"],
    ["squad depth", "medium_high", "current_snapshot_only", "Transfermarkt valuation dates", "medium", "medium", "medium_high", "P1"],
    ["star dependency", "medium", "current_snapshot_only", "Transfermarkt player values", "medium", "low", "medium", "P2"],
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate v4 research/governance reports.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--source", default="local_research_outputs", choices=["local_research_outputs"])
    args = parser.parse_args()

    ensure_v4_dirs()
    source_catalog = pd.DataFrame(SOURCE_ROWS)
    gap_matrix = pd.DataFrame(
        GAP_ROWS,
        columns=[
            "gap",
            "expected_importance",
            "availability",
            "candidate_source",
            "legal_risk",
            "technical_difficulty",
            "probable_model_impact",
            "priority",
        ],
    )
    write_csv(source_catalog, SOURCE_CATALOG_PATH, dry_run=args.dry_run)
    write_csv(gap_matrix, GAP_MATRIX_PATH, dry_run=args.dry_run)
    if args.dry_run:
        print({"dry_run": True, "docs": docs_to_write().keys()})
        return
    context = load_context(source_catalog, gap_matrix)
    for name, text in docs_to_write(context).items():
        path = DOCS_DIR / name
        path.write_text(text, encoding="utf-8")
        print(f"written: {rel(path)}")


def load_context(source_catalog: pd.DataFrame, gap_matrix: pd.DataFrame) -> dict[str, Any]:
    return {
        "sources": source_catalog,
        "gaps": gap_matrix,
        "feature_store": read_csv_if_exists(PROCESSED_V4_DIR / "match_feature_store_asof.csv"),
        "comparison": read_csv_if_exists(DIAGNOSTICS_V4_DIR / "v4_model_comparison.csv"),
        "comparison_common": read_csv_if_exists(DIAGNOSTICS_V4_DIR / "v4_model_comparison_common_v31.csv"),
        "temporal": read_csv_if_exists(DIAGNOSTICS_V4_DIR / "v4_temporal_backtest.csv"),
        "calibration": read_csv_if_exists(DIAGNOSTICS_V4_DIR / "v4_calibration_buckets.csv"),
        "coverage": read_csv_if_exists(DIAGNOSTICS_V4_DIR / "v4_coverage_segments.csv"),
        "trained_metrics": read_csv_if_exists(DIAGNOSTICS_V4_DIR / "v4_trained_softmax_metrics.csv"),
    }


def docs_to_write(context: dict[str, Any] | None = None) -> dict[str, str]:
    if context is None:
        context = load_context(pd.DataFrame(SOURCE_ROWS), pd.DataFrame(GAP_ROWS))
    return {
        "DATA_SOURCE_GOVERNANCE_V4.md": doc_source_governance(context),
        "V4_DATA_GAP_ANALYSIS.md": doc_gap_analysis(context),
        "V4_MODEL_RESEARCH_REPORT.md": doc_research_report(context),
        "V4_DATA_ACQUISITION_AND_GOVERNANCE.md": doc_acquisition_governance(context),
        "V4_FEATURE_STORE_EXPLAINED.md": doc_feature_store(context),
        "V4_MODEL_CARD.md": doc_model_card(context),
    }


def doc_source_governance(context: dict[str, Any]) -> str:
    sources = context["sources"]
    rows = sources[["source_name", "source_type", "commercial_use_risk", "allowed_to_use", "allowed_for_production", "allowed_for_backtest"]].values.tolist()
    return f"""# Data Source Governance V4

## Decision gate

Fase 0 queda documentada antes de pasar a ingesta. El catalogo estructurado esta
en `{rel(SOURCE_CATALOG_PATH)}`. Ninguna fuente se automatiza si su licencia,
ToS, API key o plan comercial no lo permite.

{md_table(["source", "type", "commercial risk", "allowed to use", "production", "backtest"], rows)}

## Rules

- No scraping irresponsable.
- No automatizar Transfermarkt web; usar solo datasets abiertos ya estructurados.
- No leer `.env`; los scripts leen solo variables ya presentes en el proceso.
- No imprimir claves.
- Cachear y presupuestar APIs.
- Separar features `leakage_safe`, `current_snapshot`, `forecast_only` y `missing`.

## Source notes

{source_notes(sources)}
"""


def doc_gap_analysis(context: dict[str, Any]) -> str:
    gaps = context["gaps"]
    return f"""# V4 Data Gap Analysis

El objetivo de v4 es pasar de un modelo vendible a uno superior, temporalmente
defendible y calibrable. La matriz completa esta en `{rel(GAP_MATRIX_PATH)}`.

{md_table(gaps.columns.tolist(), gaps.values.tolist())}

## Interpretation

Las brechas P0 son bloqueantes para un v4 que supere de forma honesta a v3.1:
resultados internacionales completos, strength of schedule, Elo dinamico y FIFA
as-of historico. Sin esas piezas, v4 puede existir como scaffold/research, pero
no debe reemplazar produccion.
"""


def doc_research_report(context: dict[str, Any]) -> str:
    comparison = context["comparison"]
    comparison_common = context["comparison_common"]
    trained_metrics = context["trained_metrics"]
    feature_store = context["feature_store"]
    rows = table_rows(comparison)
    common_rows = table_rows(comparison_common)
    decision = production_decision(comparison_common if not comparison_common.empty else comparison, trained_metrics)
    return f"""# V4 Model Research Report

## Data nueva conseguida

- Se creo estructura v4 aislada bajo `data/external/v4`, `data/raw/v4` y
  `data/processed/v4`.
- Se genero un seed local de `international_matches_clean` desde historicos del
  Mundial si no hay fuente internacional completa configurada.
- Se descargaron resultados internacionales masculinos `martj42` y FIFA ranking
  historico `Dato-Futbol` cuando la red fue autorizada.
- Se generaron Elo dinamico, forma rolling, market forecast-only, contexto WC2026
  pending y feature store.

## Data no conseguida aun

- International results completos fuera de Mundiales: martj42 fue ingerido, pero
  requiere revision de licencia/frescura y monitoreo de actualizaciones.
- FIFA historico as-of: Dato-Futbol fue ingerido hasta su corte mantenido, pero
  falta validacion legal/oficial para produccion.
- FIFA historico as-of posterior a Sept 2024: falta fuente oficial/licenciada.
- API-Football: depende de API key/plan.
- Clima, altitud, viaje y descanso reales: faltan schedule/venue geocode y
  proveedor comercial de weather si el producto es pagado.

## Features construidas

- Dynamic Elo pre-match.
- Rolling form last 5/10/20.
- Opponent-adjusted form.
- Current market/squad forecast-only.
- Context schema para venue/rest/travel.
- Candidato entrenado `v4_trained_softmax_elo_form` con split temporal y
  calibracion por temperatura en validacion.

Feature store actual: {len(feature_store)} partidos.

## Comparacion v4 vs v3.1, todos los partidos disponibles

{md_table(comparison.columns.tolist(), rows)}

## Comparacion common-subset contra v3.1

{md_table(comparison_common.columns.tolist(), common_rows)}

## Candidato entrenado temporal

{md_table(trained_metrics.columns.tolist(), table_rows(trained_metrics))}

## Decision

{decision}

## Riesgos

- Los resultados internacionales abiertos mejoran mucho la cobertura, pero
  todavia requieren revision de fuente/licencia antes de produccion.
- v3.1 baseline historico usa snapshot actual y por tanto no es leakage-free.
- v4 no debe promoverse hasta tener FIFA/matches/market/weather as-of.
"""


def doc_acquisition_governance(context: dict[str, Any]) -> str:
    return """# V4 Data Acquisition and Governance

## Directory layout

```text
data/external/v4/
data/raw/v4/
data/processed/v4/
data/processed/v4/features/
data/processed/v4/diagnostics/
scripts/v4/
```

## Scripts

- `ingest_international_results.py`: local seed, local file or martj42 GitHub.
- `ingest_fifa_rankings_history.py`: current snapshot or historical local file.
- `ingest_api_football_pre_match.py`: API-Football scaffold with key-safe status.
- `ingest_football_data_odds.py`: Football-Data odds benchmark scaffold.
- `build_venue_context.py`: official host-city scaffold, no fake altitude/weather.
- `build_rest_travel_context.py`: group-pair context scaffold.
- `build_dynamic_elo_asof.py`: dynamic Elo pre/post by match.
- `build_team_form_asof_features.py`: rolling form as-of.
- `build_squad_market_asof_features.py`: market features flagged forecast-only.
- `build_v4_feature_store.py`: feature store and diagnostics.
- `generate_v4_research_reports.py`: docs and governance CSVs.

## Safety controls

Every script has `--dry-run` and `--source`. Writers emit metadata JSON where
appropriate. API scripts do not fail destructively when keys are missing and do
not print secrets.
"""


def doc_feature_store(context: dict[str, Any]) -> str:
    store = context["feature_store"]
    columns = ", ".join(store.columns.tolist()) if not store.empty else "not generated"
    return f"""# V4 Feature Store Explained

## Output

`{rel(PROCESSED_V4_DIR / 'match_feature_store_asof.csv')}`

Rows: {len(store)}

## Columns

`{columns}`

## Leakage policy

- Dynamic Elo and rolling form are computed before each target match update.
- Current FIFA and market snapshots are stored only with `forecast_only` /
  `current_snapshot` flags.
- Missing or pending context stays marked as pending; no fake venue/weather/travel
  values are inserted.

## Candidate use

Leakage-aware research candidates use dynamic Elo and form. Forecast-only
features can be used for WC2026 prediction after disclaimers, but not in
historical leakage-free evaluation.
"""


def doc_model_card(context: dict[str, Any]) -> str:
    comparison = context["comparison"]
    comparison_common = context["comparison_common"]
    trained_metrics = context["trained_metrics"]
    decision = production_decision(comparison_common if not comparison_common.empty else comparison, trained_metrics)
    return f"""# V4 Model Card

## Model status

Research candidate only. Not promoted to production.

## Intended use

Evaluate whether as-of international form and dynamic Elo can improve WC2026
forecasting over v3.1 once complete data is acquired.

## Candidates

- `v4_dynamic_elo_form_logistic`
- `v4_poisson_dynamic_lambdas`
- `v4_ensemble_research`
- `v4_trained_softmax_elo_form`
- `v3_1_static_current_baseline` diagnostic baseline

## Evaluation summary, all available matches

{md_table(comparison.columns.tolist(), table_rows(comparison))}

## Evaluation summary, common subset with v3.1

{md_table(comparison_common.columns.tolist(), table_rows(comparison_common))}

## Trained temporal candidate

{md_table(trained_metrics.columns.tolist(), table_rows(trained_metrics))}

## Production gate

{decision}

## Ethical/commercial governance

No illegal scraping, no ToS bypassing, no betting claims, no secrets exposure,
and no replacement of v3.1 until robust leakage-free metrics improve.
"""


def source_notes(sources: pd.DataFrame) -> str:
    lines = []
    for row in sources.to_dict("records"):
        lines.append(f"### {row['source_name']}\n\n{row['notes']}\n\nURL: {row['url_or_location']}\n")
    return "\n".join(lines)


def table_rows(df: pd.DataFrame, limit: int = 30) -> list[list[Any]]:
    if df.empty:
        return []
    return df.head(limit).fillna("").astype(str).values.tolist()


def production_decision(comparison: pd.DataFrame, trained_metrics: pd.DataFrame | None = None) -> str:
    if trained_metrics is not None and not trained_metrics.empty:
        test = trained_metrics[trained_metrics["split"].astype(str).eq("test")]
        if not test.empty:
            row = test.sort_values("log_loss").iloc[0]
            return (
                f"Mejor candidato entrenado temporal: `{row['model']}` en test con log_loss={row['log_loss']} "
                f"y brier_score={row['brier_score']}. No se promueve todavia porque faltan revision legal/comercial de fuentes, "
                "validacion externa por torneos/eras, calibracion de empates y features live/as-of de disponibilidad, market temporal, sede, descanso y clima."
            )
    if comparison.empty:
        return "No hay comparacion suficiente; v4 permanece como research candidate."
    safe = comparison[comparison.get("leakage_safe_backtest", False).astype(str).str.casefold().eq("true")]
    if safe.empty:
        return "No hay candidato leakage-safe comparable; mantener v3.1 en produccion."
    best = safe.sort_values("log_loss").iloc[0]
    return (
        f"Mejor candidato leakage-aware actual: `{best['model']}` con log_loss={best['log_loss']}. "
        "No se promueve porque faltan revision legal/comercial de fuentes, calibracion/draw robusta, y features P1/P2 as-of como disponibilidad, market temporal, sede, descanso y clima."
    )


if __name__ == "__main__":
    main()
