# P2A Market Edge Backtest

P2A is an offline research layer for checking whether the current
`v4_1_weighted_softmax_elo_form` 1X2 model shows value against historical market
odds. It does not place bets, automate betting, use real money, or change
production endpoints.

## Domestic football-data pipeline vs International / World Cup pipeline

The original `scripts/odds/download_football_data.py` and
`scripts/odds/build_odds_feature_store.py` flow is domestic-league oriented.
It reads football-data.co.uk club-league CSVs under
`data/raw/odds/football_data`. That data is useful as a structural sandbox for
testing odds parsing, implied probabilities, no-vig, EV, CLV, staking, reports,
and leakage checks.

It is not the primary market source for the World Cup, World Cup qualifiers, or
national-team tournaments. Draft Analytica's World Cup layer must use
international/national-team odds stored under `data/raw/odds/international` and
built with `scripts/odds/build_international_odds_feature_store.py`.

Reusable P2A engine pieces:

- `src/odds/implied_probabilities.py`
- `src/odds/no_vig.py`
- `src/odds/ev.py`
- `src/odds/clv.py`
- `src/odds/bankroll.py`
- `src/odds/metrics.py`

World Cup / international specific pieces:

- `src/odds/international/`
- `data/mappings/national_team_aliases.yml`
- `data/processed/odds/worldcup_odds_feature_store_asof.csv`
- `scripts/backtests/backtest_worldcup_market_edge_v4_1.py`
- `scripts/reports/build_worldcup_market_edge_report.py`

Domestic rows are excluded by default from P2A-WC. Use
`--competition-scope all` only for explicit diagnostics, never to declare World
Cup edge.

## What P2A Does

- Downloads or reads historical football-data.co.uk CSV odds.
- Normalizes 1X2 bookmaker columns into one row per match/bookmaker/snapshot.
- Applies manual team aliases from `data/mappings/team_name_aliases.yml`.
- Joins odds to the v4 feature store with deterministic date/team matching.
- Converts decimal odds to raw implied probabilities.
- Removes vig with multiplicative, Shin, and power methods.
- Generates offline v4.1 predictions from frozen weights.
- Compares model probabilities against no-vig market probabilities.
- Simulates flat or fractional-Kelly staking offline.
- Reports EV, edge, ROI, drawdown, CLV, calibration, and segment metrics.

## Download Odds

Football-data season URLs use `mmz4281/{season_code}/{league}.csv`. A start
year like `2018` maps to season code `1819`.

```powershell
python scripts/odds/download_football_data.py `
  --leagues E0,E1,SP1,I1,D1,F1,N1,P1 `
  --seasons 2018,2019,2020,2021,2022,2023,2024,2025 `
  --output data/raw/odds/football_data `
  --force false
```

If internet is unavailable, place football-data CSVs manually in
`data/raw/odds/football_data` using names like `E0_2018.csv`.

## Build Odds Feature Store

```powershell
python scripts/odds/build_odds_feature_store.py `
  --raw-dir data/raw/odds/football_data `
  --feature-store data/processed/v4/match_feature_store_asof.csv `
  --aliases data/mappings/team_name_aliases.yml `
  --output data/processed/odds/odds_feature_store_asof.csv `
  --date-tolerance-days 2
```

Audit files are written to `data/processed/odds/`:

- `unmatched_teams.csv`
- `ambiguous_team_matches.csv`
- `match_join_audit.csv`
- `odds_build_warnings.csv`

No fuzzy match is accepted silently.

## Generate Offline v4.1 Predictions

```powershell
python scripts/backtests/generate_v4_1_predictions_asof.py `
  --feature-store data/processed/v4/match_feature_store_asof.csv `
  --output data/processed/predictions/v4_1_predictions_asof.csv
```

This reads frozen v4.1 weights and writes:

- `match_id`
- `match_date`
- `home_team`
- `away_team`
- `split`
- `p_home_model`
- `p_draw_model`
- `p_away_model`
- `y_true`
- `model_name`
- `model_version`

## Run Market Edge Backtest

```powershell
python scripts/backtests/backtest_market_edge_v4_1.py `
  --predictions data/processed/predictions/v4_1_predictions_asof.csv `
  --odds data/processed/odds/odds_feature_store_asof.csv `
  --split test `
  --market-source pinnacle_closing `
  --novig-method shin `
  --stake-mode flat `
  --flat-stake 1.0 `
  --ev-threshold 0.03 `
  --edge-threshold 0.02 `
  --min-odds 1.60 `
  --max-odds 5.00 `
  --output data/processed/backtests/market_edge_v4_1
```

Outputs:

- `market_edge_backtest_rows.csv`
- `summary.json`
- `segment_metrics.csv`
- `equity_curve.csv`

## Build Report

```powershell
python scripts/reports/build_market_edge_report.py `
  --backtest-dir data/processed/backtests/market_edge_v4_1 `
  --output reports/market_edge_v4_1_report.md
```

Figures, when possible, are written under
`reports/figures/market_edge_v4_1/`.

## Interpreting EV, Edge, and CLV

`edge_prob = p_model - p_market_novig`.

`EV = p_model * decimal_odds - 1`.

CLV compares the price taken against the closing price:

`clv_decimal = odds_taken / closing_odds - 1`.

Positive CLV means the simulated price was better than the close. CLV is the
main process KPI because realized ROI is noisy, especially in small samples.

If the backtest uses closing odds as `odds_taken`, the run is marked
`diagnostic_only=true` and CLV is not treated as valid for that same line.

## What This Report Does Not Mean

- Log Loss does not prove betting edge.
- A positive ROI in a small sample does not prove a profitable strategy.
- Closing-line diagnostic results are not a pre-close betting simulation.
- P2A does not recommend or automate real bets.

The report must say `muestra insuficiente` when there are fewer than 400-500
relevant opportunities or bets.

## Leakage Rules

- Closing odds are never used as model features.
- Results are not used to create `bet_flag`.
- Closing odds are only used as CLV benchmark.
- If closing odds are used as the taken price, the backtest is diagnostic only.
- Joins are audited; unmatched or ambiguous matches are not silently accepted.

## Next Phases

- P2B: segment calibration.
- P2C: XGBoost/LightGBM challenger.
- P2D: Dixon-Coles.
- P2E: KAN goal model.
- P2F: final stacking.
- P2G: paper trading dashboard.
