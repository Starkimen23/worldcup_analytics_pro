# P2A-WC World Cup Odds Pipeline

P2A-WC is the offline odds layer for FIFA World Cup, World Cup qualifiers,
continental championships, Nations League, Gold Cup, Asian Cup, AFCON, and
international friendlies. It does not touch production, does not replace v4.1,
does not modify `/predict/match`, and does not automate betting.

## Why football-data domestic is not enough

football-data.co.uk league CSVs are domestic club data. They are useful for
testing the odds engine, but they are not the evidence source for a World Cup
edge claim. World Cup validation requires international/national-team odds with
auditable timestamps, bookmakers, and fixture matching.

## Supported local sources

- Sportmonks JSON exports:
  `data/raw/odds/international/sportmonks/*.json`
- TheStatsAPI JSON exports:
  `data/raw/odds/international/thestatsapi/*.json`
- The Odds API JSON exports:
  `data/raw/odds/international/theoddsapi/*.json`
- Manual CSV exports:
  `data/raw/odds/international/**/*.csv`
- Manual XLSX exports:
  `data/raw/odds/international/**/*.xlsx`

No live credentials are required for tests. Invalid sheets/files are logged and
the builder continues.

## Build the odds feature store

```powershell
python scripts/odds/build_international_odds_feature_store.py `
  --inputs data/raw/odds/international `
  --draft-matches data/processed/v4/match_feature_store_asof.csv `
  --competition-scope international `
  --output data/processed/odds/worldcup_odds_feature_store_asof.csv
```

Audit outputs:

- `data/processed/odds/worldcup_unmatched_teams.csv`
- `data/processed/odds/worldcup_ambiguous_team_matches.csv`
- `data/processed/odds/worldcup_match_join_audit.csv`
- `data/processed/odds/worldcup_odds_build_warnings.csv`

Default `--competition-scope international` excludes domestic leagues. Use
`worldcup` for finals only. Use `all` only for explicit diagnostics.

## Generate v4.1 international predictions

```powershell
python scripts/backtests/generate_v4_1_predictions_asof.py `
  --competition-scope international `
  --output data/processed/predictions/v4_1_predictions_international_asof.csv
```

This reuses frozen v4.1 weights. It is an offline research export, not a model
replacement.

## Run the World Cup / international backtest

```powershell
python scripts/backtests/backtest_worldcup_market_edge_v4_1.py `
  --predictions data/processed/predictions/v4_1_predictions_international_asof.csv `
  --odds data/processed/odds/worldcup_odds_feature_store_asof.csv `
  --competition-scope international `
  --split test `
  --market-source pinnacle `
  --novig-method shin `
  --stake-mode flat `
  --flat-stake 1.0 `
  --ev-threshold 0.03 `
  --edge-threshold 0.02 `
  --min-odds 1.60 `
  --max-odds 5.00 `
  --output data/processed/backtests/worldcup_market_edge_v4_1
```

Then build the report:

```powershell
python scripts/reports/build_worldcup_market_edge_report.py `
  --backtest-dir data/processed/backtests/worldcup_market_edge_v4_1 `
  --output reports/worldcup_market_edge_v4_1_report.md
```

## World Cup 2026 current odds monitor

```powershell
python scripts/odds/import_worldcup_odds_local.py `
  --input data/raw/odds/international/worldcup_2026 `
  --output data/processed/odds/worldcup_2026_current_odds.csv
```

This also writes `reports/worldcup_2026_ev_candidates.md`. The report uses
"candidate", "disagreement", and "model value estimate" language. It does not
call rows bets and does not claim realized edge.

## Fast public acquisition mode

P2C-WC adds a responsible public acquisition layer for quick source discovery
and local imports. It prefers public CSV/XLSX/JSON exports and only attempts
light HTML table extraction when robots and public access allow it.

Preferred source order:

- Footiqo World Cup export/table, if public export exists.
- Football-Data World Cup XLSX/CSV, if public World Cup files exist.
- Kaggle datasets downloaded manually into local folders.
- BetExplorer/OddsPortal only through public/manual paths without login,
  captcha, paywall, Cloudflare bypass, or anti-bot evasion.
- Manual CSV/XLSX exports as the fastest fallback.

Run discovery:

```powershell
.\.venv\Scripts\python.exe scripts\odds\discover_public_worldcup_odds_sources.py
```

Try Footiqo:

```powershell
.\.venv\Scripts\python.exe scripts\odds\fetch_footiqo_worldcup_odds.py --dry-run false
```

Try Football-Data World Cup XLSX/CSV:

```powershell
.\.venv\Scripts\python.exe scripts\odds\fetch_football_data_worldcup_xlsx.py --dry-run false
```

Import manually downloaded Kaggle datasets:

```powershell
.\.venv\Scripts\python.exe scripts\odds\import_kaggle_odds_dataset.py `
  --input data\raw\odds\international\kaggle `
  --competition-scope international
```

Scrape one simple public table:

```powershell
.\.venv\Scripts\python.exe scripts\odds\scrape_public_odds_table.py `
  --url "https://example.com/world-cup/odds" `
  --source-name custom_public_table `
  --competition-scope worldcup
```

If a site blocks scraping, requires login, shows captcha, enforces paywall, or
uses anti-bot protection, stop automation and use
`docs/quant_betting/manual_worldcup_odds_export.md` only if the UI permits a
normal browser export.

Review:

- `data/processed/odds/public_source_discovery/worldcup_public_sources_report.md`
- `data/processed/odds/worldcup_odds_import_audit.csv`
- `data/processed/odds/worldcup_odds_source_coverage.csv`
- `data/processed/odds/worldcup_unmatched_teams.csv`
- `data/processed/odds/worldcup_ambiguous_team_matches.csv`

Build candidates after import:

```powershell
.\.venv\Scripts\python.exe scripts\reports\build_worldcup_ev_candidates_report.py
```

Candidate reports are paper-tracking only. They do not declare bets or realized
edge.

## Future odds fixtures without internal_match_id

The Odds API can publish current/future World Cup fixtures before those matches
exist in `data/processed/v4/match_feature_store_asof.csv`. In that case the odds
store has valid 1X2 prices but no `internal_match_id`, so the historical
prediction export cannot join to the market rows.

P2F-WC creates a temporary research bridge:

```powershell
.\.venv\Scripts\python.exe scripts\odds\build_worldcup_future_fixtures_from_odds.py `
  --odds data\processed\odds\worldcup_odds_feature_store_asof.csv `
  --output data\processed\odds\worldcup_future_fixtures_from_odds.csv

.\.venv\Scripts\python.exe scripts\backtests\build_v4_1_future_features_from_odds.py `
  --fixtures data\processed\odds\worldcup_future_fixtures_from_odds.csv `
  --output data\processed\features\v4_1_future_features_from_odds.csv

.\.venv\Scripts\python.exe scripts\backtests\generate_v4_1_predictions_for_odds_fixtures.py `
  --features data\processed\features\v4_1_future_features_from_odds.csv `
  --output data\processed\predictions\v4_1_predictions_worldcup_odds_fixtures_asof.csv

.\.venv\Scripts\python.exe scripts\reports\build_worldcup_ev_candidates_report.py `
  --predictions data\processed\predictions\v4_1_predictions_worldcup_odds_fixtures_asof.csv `
  --price-mode best `
  --ev-threshold 0.03 `
  --edge-threshold 0.02 `
  --min-odds 1.40 `
  --max-odds 8.00 `
  --min-bookmakers 3 `
  --min-feature-quality 0.70
```

When no `internal_match_id` exists, the fixture builder creates
`research_fixture_id = wc2026_odds_<stable_hash>` from source, source fixture,
teams, kickoff, and match date. Joins prefer `research_fixture_id`, then
`source_fixture_id`, then historical `match_id`.

The feature builder recreates the 9 frozen v4.1 inputs from as-of team history
only: Elo difference, form point difference, form goal difference, opponent Elo
difference, rest difference, neutral flag, friendly flag, qualifier flag, and
major-tournament flag. Odds, market probabilities, closing prices, and future
results are never used as model features.

The prediction builder reuses the frozen v4.1 weighted softmax weights, training
means/stds, feature order, and temperature scaling. It does not require `y_true`
or `internal_match_id`.

The EV report can evaluate bookmaker rows or consensus prices:

- `--price-mode bookmaker`: every bookmaker price remains separate.
- `--price-mode best`: uses the best available price per outcome and records the
  best bookmaker per outcome.
- `--price-mode median`: uses median market odds per fixture.
- `--price-mode average`: uses average market odds per fixture.

Future/current fixtures remain `diagnostic_only=true` because there is no final
result, no settled profit, and no final CLV. The report distinguishes:

- EV candidate: model-vs-market disagreement that clears configured filters.
- Paper tracking: an offline row to monitor current price, closing price, and
  eventual result later.
- Final CLV: only available after a distinct closing snapshot is collected.
- Realized ROI: only available after settled results and simulated stakes.

Convenience command:

```powershell
.\.venv\Scripts\python.exe scripts\pipelines\run_worldcup_odds_ev_pipeline.py `
  --fetch-odds false `
  --source theoddsapi `
  --sport-key soccer_fifa_world_cup `
  --regions us,uk,eu,au `
  --markets h2h `
  --price-mode best `
  --ev-threshold 0.03 `
  --edge-threshold 0.02
```

## Candidate sanity audit and CLV snapshot tracking

P2G-WC audits the candidates produced by P2F before treating them as useful
paper-tracking rows. A high count such as 19 candidates out of 48 opportunities
can be a real model-vs-market disagreement, but it can also be caused by team
order mistakes, unusual feature values, a single outlier bookmaker, or a best
price that disappears when compared with the median market.

Run the candidate sanity audit:

```powershell
.\.venv\Scripts\python.exe scripts\reports\audit_worldcup_ev_candidates.py `
  --candidates data\processed\backtests\worldcup_2026_paper_tracking_candidates.csv `
  --features data\processed\features\v4_1_future_features_from_odds.csv `
  --predictions data\processed\predictions\v4_1_predictions_worldcup_odds_fixtures_asof.csv `
  --odds data\processed\odds\worldcup_odds_feature_store_asof.csv `
  --output reports\worldcup_2026_ev_candidates_audit.md
```

Outputs:

- `reports/worldcup_2026_ev_candidates_audit.md`
- `data/processed/backtests/worldcup_2026_ev_candidates_audit.csv`
- `data/processed/backtests/worldcup_2026_ev_candidates_flags.csv`

The audit compares each candidate against `best`, `median`, and `average`
pricing. A `robust_candidate` keeps EV and edge above thresholds in all three
price modes. A `best_only_candidate` is fragile because the positive EV depends
on the most favorable displayed price. Median price is the safer consensus view
because it is less sensitive to one stale or aggressive bookmaker; average price
is useful as a second consensus check but can still be pulled by outliers.

Grades:

- `A`: robust, no critical flags, high feature quality.
- `B`: robust with minor warnings.
- `C`: fragile, best-price dependent, or has feature/market warnings.
- `D`: weak candidate with several non-critical risks.
- `REJECT`: critical issue such as team-order mismatch, invalid odds, invalid
  probability vector, missing critical features, or club/team contamination.

Snapshot tracking stores the current odds/candidate state and compares future
runs against the previous odds snapshot:

```powershell
.\.venv\Scripts\python.exe scripts\backtests\update_worldcup_clv_snapshots.py `
  --current-odds data\processed\odds\worldcup_odds_feature_store_asof.csv `
  --current-candidates data\processed\backtests\worldcup_2026_paper_tracking_candidates.csv `
  --output-dir data\processed\odds\snapshots
```

Outputs:

- timestamped `odds_snapshot_*.csv`
- timestamped `candidates_snapshot_*.csv`
- `data/processed/odds/snapshots/latest_clv_tracking.csv`
- `reports/worldcup_2026_clv_snapshot_report.md`

`CLV so far` is calculated as `odds_taken / odds_current - 1`. Positive CLV so
far means the tracked price has moved down since it was taken, which is good for
the paper ticket. Negative CLV so far means the market moved up. This is not
final CLV until a distinct closing snapshot near kickoff is collected, and it is
not ROI because the fixture result is still unknown.

Daily/offline convenience command:

```powershell
.\.venv\Scripts\python.exe scripts\pipelines\run_worldcup_odds_ev_pipeline.py `
  --fetch-odds true `
  --source theoddsapi `
  --sport-key soccer_fifa_world_cup `
  --regions us,uk,eu,au `
  --markets h2h `
  --price-mode best `
  --ev-threshold 0.03 `
  --edge-threshold 0.02 `
  --min-odds 1.40 `
  --max-odds 8.00 `
  --min-bookmakers 3 `
  --min-feature-quality 0.70 `
  --audit-candidates true `
  --update-clv-snapshot true
```

## Interpreting metrics

- Model accuracy: log loss, Brier, RPS, and calibration of probabilities.
- `edge_prob`: model probability minus no-vig market probability.
- `EV`: `p_model * decimal_odds - 1`.
- `CLV`: odds taken versus closing odds, valid only when timestamps differ.
- `ROI`: realized profit over stake, valid only for historical settled rows.

Current 2026 odds can produce model-vs-market candidates, but not realized
edge. A real World Cup edge backtest needs historical international odds,
settled results, clear opening/current/closing timestamps, and enough sample.

## diagnostic_only

The system reports `diagnostic_only=true` when evidence is incomplete or risky:

- no odds rows
- no joined model/market opportunities
- future odds only with no results
- domestic rows in default scope
- closing odds used as the taken price
- CLV invalid because odds taken equals closing odds
- fewer than 400 opportunities
- fewer than 100 selected candidates with results
- one-bookmaker or no sharp/exchange benchmark warnings

## Next phases

- P2B-WC: source acquisition and coverage audit
- P2C-WC: calibration by international segments
- P2D-WC: XGBoost/LightGBM challenger
- P2E-WC: Dixon-Coles international scoreline model
- P2F-WC: future odds fixture prediction bridge
- P2G-WC: paper trading dashboard
- P2H-WC: KAN lambda challenger
