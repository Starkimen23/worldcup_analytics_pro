# Data Source Governance V4

## Decision gate

Fase 0 queda documentada antes de pasar a ingesta. El catalogo estructurado esta
en `data/processed/diagnostics/v4_data_source_catalog.csv`. Ninguna fuente se automatiza si su licencia,
ToS, API key o plan comercial no lo permite.

| source | type | commercial risk | allowed to use | production | backtest |
| --- | --- | --- | --- | --- | --- |
| StatsBomb Open Data | event/xG open data | medium | yes_with_attribution | legal_review_required_for_commercial_claims | yes_when_asof_filtered_to_available_matches |
| API-Football / API-Sports | paid/API live and pre-match football feed | low_to_medium_if_paid_plan_matches_use | yes_if_key_and_plan | yes_if_subscription_terms_allow | yes_only_for_historical_payloads_with_dates |
| Football-Data.co.uk | results and odds CSV archive | medium | research_benchmark_with_review | legal_review_required | benchmark_only_not_wc_team_training |
| martj42 international_results | men's international results open dataset | low | yes | yes_with_source_review | yes |
| FIFA official rankings history | ranking snapshots | medium | manual_snapshot_or_licensed_api | legal_review_required | yes_if_snapshots_are_true_asof |
| Dato-Futbol historical FIFA ranking | historical FIFA ranking CSV | medium | research_with_source_review | legal_review_required | yes_for_research_asof |
| Transfermarkt open datasets (dcaribou) | market value and player dataset | low_to_medium_due_original_site_context | yes_with_review | yes_with_legal_review | yes_only_when_valuation_dates_are_asof |
| Open-Meteo | weather API | medium_if_free_tier_used_commercially | prototype_noncommercial_or_paid_commercial | paid_plan_required_for_commercial_app | yes_if_historical_weather_endpoint/licence_used |
| FIFA WC2026 venues and schedule | official tournament configuration | medium | yes_for_reference_with_citation | legal_review_required_for_redistribution | not_historical_training_source |

## Rules

- No scraping irresponsable.
- No automatizar Transfermarkt web; usar solo datasets abiertos ya estructurados.
- No leer `.env`; los scripts leen solo variables ya presentes en el proceso.
- No imprimir claves.
- Cachear y presupuestar APIs.
- Separar features `leakage_safe`, `current_snapshot`, `forecast_only` y `missing`.

## Source notes

### StatsBomb Open Data

Current repo already uses it; preserve attribution and coverage flags.

URL: https://github.com/statsbomb/open-data

### API-Football / API-Sports

Missing key should write diagnostics, not fail destructively.

URL: https://www.api-football.com/documentation

### Football-Data.co.uk

Useful to benchmark market calibration, not to train WC national-team strength directly.

URL: https://www.football-data.co.uk/data

### martj42 international_results

Best candidate for v4 leakage-aware international form if local/network access is approved.

URL: https://github.com/martj42/international_results

### FIFA official rankings history

Current repo only has current snapshot, forecast-only for historical tests.

URL: https://inside.fifa.com/fifa-world-ranking/men?view=history

### Dato-Futbol historical FIFA ranking

Used to improve v4 historical FIFA as-of coverage without scraping FIFA directly.

URL: https://github.com/Dato-Futbol/fifa-ranking

### Transfermarkt open datasets (dcaribou)

Current snapshots are forecast-only for backtesting unless valuation dates are joined as-of.

URL: https://github.com/dcaribou/transfermarkt-datasets

### Open-Meteo

Do not use free non-commercial tier for paid Draft Analytica product.

URL: https://open-meteo.com/en/terms

### FIFA WC2026 venues and schedule

Existing group/bracket local files are treated as configuration.

URL: https://www.fifa.com/en/tournaments/mens/worldcup/canadamexicousa2026

