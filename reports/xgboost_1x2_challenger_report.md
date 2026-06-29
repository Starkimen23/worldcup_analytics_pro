# XGBoost 1X2 Shadow Challenger Report

generated_at: `2026-06-29T00:27:15+00:00`

## Decision

| metric | value |
| --- | --- |
| xgb_better_than_v4_1 | False |
| xgb_shadow_approved | False |
| promote_to_shadow | False |
| promote_to_production | False |
| reason | XGBoost is not clearly better than v4.1; failed checks: better_log_loss_test, better_or_similar_ece_test, lower_draw_calibration_gap_test. |

## Temporal Split

| split | rows | min_year | max_year | class_counts |
| --- | --- | --- | --- | --- |
| train | 33588 | 1872 | 2009 | {"away_win": 9379, "draw": 7564, "home_win": 16645} |
| validation | 7709 | 2010 | 2017 | {"away_win": 2216, "draw": 1800, "home_win": 3693} |
| test | 8174 | 2018 | 2026 | {"away_win": 2378, "draw": 1886, "home_win": 3910} |

## Comparative Metrics

| model | split | accuracy | balanced_accuracy | log_loss | brier_score | ranked_probability_score | ece | draw_f1 | draw_brier | draw_calibration_gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v4_1_weighted_softmax_elo_form | validation | 0.567129 | 0.50734 | 0.918258 | 0.539524 | 0.180007 | 0.028276 | 0.262139 | 0.179509 | 0.070492 |
| v4_1_weighted_softmax_elo_form | test | 0.591048 | 0.520411 | 0.88095 | 0.516862 | 0.17062 | 0.019664 | 0.226667 | 0.175623 | 0.057899 |
| xgboost_1x2_challenger | validation | 0.555584 | 0.520541 | 0.929579 | 0.550078 | 0.184024 | 0.033961 | 0.302742 | 0.182029 | 0.0857 |
| xgboost_1x2_challenger | test | 0.578664 | 0.532265 | 0.891624 | 0.52596 | 0.174158 | 0.040433 | 0.279403 | 0.177645 | 0.074268 |

## Guardrails

- diagnostic_only: `true`
- production endpoint touched: `false`
- odds used as features: `false`
- betting automation: `false`
- calibration: validation temperature scaling

## Artifacts

- model: `models/xgboost/xgb_1x2_challenger.pkl`
- metadata: `models/xgboost/xgb_1x2_challenger_metadata.json`
- metrics: `data/processed/backtests/xgboost_1x2_challenger_metrics.csv`
- validation/test predictions: `data/processed/backtests/xgboost_1x2_challenger_predictions.csv`
