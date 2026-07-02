# Daily V4 Pipeline Report

## Data And Features
- Matches rows: 49516
- Latest match date: 2026-07-01
- New matches processed by Elo: 49516
- Dynamic Elo rows: 49516
- Current Elo rows: 340
- Feature store rows: 49516
- Latest feature-store match date: 2026-07-01
- Result correction audit rows: 0

## Governance
- Review required: False
- Review reasons: none
- Match row delta: 0
- Feature-store row delta: 23
- Feature-store changed rows (material): 1244
- Feature-store exact aligned changed rows: 36326
- Predictive feature changed rows: 1244
- Predictive precision-only changed rows: 35082
- Metadata changed rows: 23
- Context/non-served feature changed rows: 0
- Target changed rows: 0
- Structural added columns: none
- Structural removed columns: none
- Feature-store common/add/remove rows: 49493/23/0
- Feature-store added backfill rows: 13
- Feature-store order changed: True
- Expected rebuild change: True
- Feature numeric tolerance: 0.001
- Top predictive changed columns: elo_diff_pre=949, elo_pre_home=670, elo_pre_away=665, average_opponent_elo_last_10_away=662, average_opponent_elo_last_10_home=655, days_since_last_match_home=6, +5 more
- Top precision-only columns: average_opponent_elo_last_10_away=33246, average_opponent_elo_last_10_home=33190, elo_pre_home=17786, elo_pre_away=17493, elo_diff_pre=11065
- Top metadata changed columns: match_id=23
- New match count: 0
- Backfill match count: 0
- Backfill min date: None
- Dynamic Elo reason: incremental_backfill_detected
- Warnings: none

## Calibration And Backtest
- Evidence files: data/processed/v4/diagnostics/v4_model_comparison.csv, data/processed/v4/diagnostics/v4_temporal_backtest.csv, data/processed/v4/diagnostics/v4_1_weighted_softmax_metrics.csv, data/processed/v4/diagnostics/v4_1_weighted_softmax_acceptance.csv, data/processed/v4/diagnostics/daily_model_calibration_summary.json
- Daily calibration ran: True
- Daily calibration reason: feature_store_changed
- V4.1 acceptance available: True
- V4.1 acceptance passed: True

## Promotion
- Production model changed: False
- Candidate generated: True
- Promotion recommendation: promotable
- Auto promotion enabled: False
- Active model change requires explicit flag: True
- Notes: Daily refresh updates data/features and records calibration/backtest evidence. Model promotion remains a separate gated decision.
