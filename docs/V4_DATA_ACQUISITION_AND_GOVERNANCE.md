# V4 Data Acquisition and Governance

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
