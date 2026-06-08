# Draw Post-Processing Audit

## Holdout Scope

| scope_name | source | match_scope | split_protocol | folds | rows_evaluated | unique_matches | years | brier_score | log_loss | ece | validation_set_changed_vs_previous | leakage_removed | leakage_note | accuracy | draw_precision | draw_recall | draw_f1 | home_precision | home_recall | home_f1 | away_precision | away_recall | away_f1 | non_draw_accuracy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| previous_global_v31_baseline | data/processed/diagnostics/model_v31_backtest_summary.json | load_worldcup_csv('matches'); no mens-only filter | single global static-snapshot backtest | 1 | 1248 | 1248 | 1930,1934,1938,1950,1954,1958,1962,1966,1970,1974,1978,1982,1986,1990,1991,1994,1995,1998,1999,2002,2003,2006,2007,2010,2011,2014,2015,2018,2019,2022 | 0.602482 | 1.01934 | 0.037001 | False | False | Static current ratings/features were used. |  |  |  |  |  |  |  |  |  |  |  |
| current_v31_base_reported_cv16_mean | validation/calibration_strategy_results.csv + validation/temporal_cv_results.csv | mens_world_cup only from data/processed/matches.csv | 6 expanding + 3 recent + 7 strict_loto folds; metric is unweighted fold mean | 16 | 1024 | 448 | 1998,2002,2006,2010,2014,2018,2022 | 0.556321 | 0.941468 | 0.110511 | True | False | Train/test year overlap is checked, but base probabilities still inherit current-snapshot feature leakage risk. |  |  |  |  |  |  |  |  |  |  |  |
| current_global_mens_world_cup_diagnostic | scripts/audit_model_calibration_temporal.py::filter_mens_world_cup_matches | mens_world_cup only, all available tournaments | single global diagnostic, not the 0.556 fold-mean metric | 1 | 964 | 964 | 1930,1934,1938,1950,1954,1958,1962,1966,1970,1974,1978,1982,1986,1990,1994,1998,2002,2006,2010,2014,2018,2022 | 0.593814 | 0.995163 | 0.059366 | True | False | This removes non-men's WC scope, not leakage-risk matches. | 0.523859 | 0 | 0 | 0 | 0.637343 | 0.677481 | 0.656799 | 0.36855 | 0.663717 | 0.473933 | 0.673333 |
| removed_from_previous_by_scope_filter | data/processed/matches.csv | womens_world_cup | removed before current v3.2 audit predictions | 0 | 284 | 284 | 1991,1995,1999,2003,2007,2011,2015,2019 |  |  |  | True | False | Rows were removed by competition scope, not because leakage was proven row-by-row. |  |  |  |  |  |  |  |  |  |  |  |

## Task A

| scope | metric | value |
| --- | --- | --- |
| cv_fold_weighted_holdout | n_matches | 1024 |
| cv_fold_weighted_holdout | n_actual_draws | 236 |
| cv_fold_weighted_holdout | max_draw_probability | 0.3155 |
| cv_fold_weighted_holdout | p90_draw_probability | 0.2607 |
| cv_fold_weighted_holdout | mean_draw_probability_on_actual_draws | 0.236919 |
| cv_fold_weighted_holdout | mean_home_probability_on_actual_draws | 0.414 |
| cv_fold_weighted_holdout | mean_away_probability_on_actual_draws | 0.349087 |
| cv_fold_weighted_holdout | max_draw_probability_match_id | M-2006-37 |
| cv_fold_weighted_holdout | max_draw_probability_fixture | Iran vs Angola |
| cv_fold_weighted_holdout | max_draw_probability_actual_result | draw |
| cv_fold_weighted_holdout | argmax_draw_predictions | 0 |

## Best Strategy Rows

| strategy | parameter | folds | draw_precision | draw_recall | draw_f1 | brier_score | brier_delta_vs_baseline | log_loss | ece | home_f1 | home_f1_delta_vs_baseline | away_f1 | away_f1_delta_vs_baseline | non_draw_accuracy | non_draw_accuracy_delta_vs_baseline | degrades_home_away_prediction | passes_session_gate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B2_threshold_adjustment | threshold=0.25 | 16 | 0.298709 | 0.357677 | 0.323719 | 0.556321 | 0 | 0.941468 | 0.122345 | 0.663365 | -0.016173 | 0.531102 | -0.069152 | 0.594217 | -0.150039 | True | False |
| B3_draw_isotonic_column | crossfit_train_split | 16 | 0.369792 | 0.080738 | 0.131148 | 0.556924 | 0.000603 | 0.960768 | 0.099494 | 0.67992 | 0.000383 | 0.594688 | -0.005566 | 0.723945 | -0.020311 | True | False |
| B2_threshold_adjustment | threshold=0.27 | 16 | 0.395833 | 0.042192 | 0.074702 | 0.556321 | 0 | 0.941468 | 0.116212 | 0.68412 | 0.004582 | 0.585688 | -0.014566 | 0.731448 | -0.012808 | True | False |
| B2_threshold_adjustment | threshold=0.29 | 16 | 0.125 | 0.008333 | 0.015625 | 0.556321 | 0 | 0.941468 | 0.111193 | 0.680917 | 0.001379 | 0.600253 | 0 | 0.744256 | 0 | False | False |
| B2_threshold_adjustment | threshold=0.31 | 16 | 0.125 | 0.008333 | 0.015625 | 0.556321 | 0 | 0.941468 | 0.111193 | 0.680917 | 0.001379 | 0.600253 | 0 | 0.744256 | 0 | False | False |

## Gate Result

Best row passing draw_F1 >= 0.15, Brier delta <= +0.005 and ECE <= 0.08: None.
