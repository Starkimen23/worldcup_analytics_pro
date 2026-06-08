# V4 Feature Store Explained

## Output

`data/processed/v4/match_feature_store_asof.csv`

Rows: 49339

## Columns

`match_id, match_date, home_team, away_team, home_score, away_score, result, match_importance, neutral, source, elo_pre_home, elo_pre_away, elo_diff_pre, last_10_points_home, last_10_points_away, goal_diff_last_10_home, goal_diff_last_10_away, average_opponent_elo_last_10_home, average_opponent_elo_last_10_away, days_since_last_match_home, days_since_last_match_away, fifa_current_rank_home, fifa_current_rank_away, fifa_rank_asof_home, fifa_rank_asof_away, fifa_points_asof_home, fifa_points_asof_away, fifa_ranking_date_home, fifa_ranking_date_away, fifa_feature_status, squad_market_value_home, squad_market_value_away, top5_value_share_home, top5_value_share_away, market_feature_status, context_feature_status, leakage_safe_core_features_available, leakage_safe_feature, current_snapshot_feature, forecast_only_feature, missing_feature`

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
