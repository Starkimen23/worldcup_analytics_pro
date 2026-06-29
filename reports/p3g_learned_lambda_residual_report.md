# P3G Learned Lambda Residual Audit

## Decision

| metric | value |
| --- | --- |
| model_version | p3g_2026_06_29 |
| evaluated_matches | 1248 |
| home_best_iteration | 131 |
| away_best_iteration | 21 |
| promote_to_shadow | False |
| promote_to_production | False |
| production_change_recommended | False |
| reason | P3G not production-ready; failed guardrails: test_scoreline_log_loss_not_worse, test_scoreline_log_loss_improves, over_2_5_gap_not_worse, over_2_5_gap_under_0_012 |
| failure_diagnosis | temporal overfitting or split instability: validation improved but test worsened; goal-volume calibration moved in the wrong direction; xG signal coverage is sparse in the historical training frame |

## Guardrails

| check | passed |
| --- | --- |
| validation_scoreline_log_loss_improves | True |
| test_scoreline_log_loss_not_worse | False |
| test_scoreline_log_loss_improves | False |
| global_scoreline_log_loss_improves | True |
| total_goals_bias_improves | True |
| total_goals_bias_under_0_10 | True |
| over_2_5_gap_not_worse | False |
| over_2_5_gap_under_0_012 | False |
| exact_score_top1_not_materially_worse | True |
| exact_score_top1_at_or_above_baseline | True |
| p2f_simulation_separation_ok | True |
| tests_passed | True |

## Baseline vs P3G

| variant | split | scoreline_log_loss | exact_score_top1_accuracy | avg_pred_total_goals | avg_actual_total_goals | total_goals_bias | over_2_5_predicted_rate | over_2_5_actual_rate | over_2_5_gap_abs | one_x_two_log_loss | one_x_two_brier | draw_bucket_winner_count |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| baseline_v31 | validation | 3.09346 | 0.086207 | 2.76656 | 2.72414 | 0.04242 | 0.521026 | 0.525862 | 0.004836 | 0.976725 | 0.573719 | 0 |
| p3g_learned_lambda_residual | validation | 3.09109 | 0.112069 | 2.838 | 2.72414 | 0.113866 | 0.536317 | 0.525862 | 0.010455 | 0.961192 | 0.567456 | 0 |
| baseline_v31 | test | 2.86714 | 0.09375 | 2.73733 | 2.6875 | 0.049826 | 0.514112 | 0.46875 | 0.045362 | 0.942998 | 0.545457 | 0 |
| p3g_learned_lambda_residual | test | 2.88071 | 0.109375 | 2.6314 | 2.6875 | -0.056103 | 0.487659 | 0.46875 | 0.018909 | 0.950645 | 0.555852 | 0 |
| baseline_v31 | all | 3.24064 | 0.101763 | 2.78054 | 2.91426 | -0.133721 | 0.524132 | 0.539263 | 0.015131 | 1.0178 | 0.601372 | 0 |
| p3g_learned_lambda_residual | all | 3.01774 | 0.125 | 2.9665 | 2.91426 | 0.052233 | 0.558948 | 0.539263 | 0.019686 | 0.89411 | 0.524196 | 0 |

## Feature Availability

| metric | value |
| --- | --- |
| rows | 1248 |
| home_history_zero_rate | 0.002404 |
| away_history_zero_rate | 0.000801 |
| v4_feature_fallback_rate | 0.003205 |
| xg_coverage_rate | 0.175481 |

## Total Goals Calibration

| variant | split | bucket | predicted_rate | observed_rate | gap |
| --- | --- | --- | --- | --- | --- |
| baseline_v31 | validation | 0 | 0.064626 | 0.051724 | 0.012902 |
| baseline_v31 | validation | 1 | 0.175067 | 0.224138 | -0.049071 |
| baseline_v31 | validation | 2 | 0.239281 | 0.198276 | 0.041005 |
| baseline_v31 | validation | 3 | 0.219726 | 0.297414 | -0.077688 |
| baseline_v31 | validation | 4 | 0.152353 | 0.103448 | 0.048905 |
| baseline_v31 | validation | 5+ | 0.148947 | 0.125 | 0.023947 |
| baseline_v31 | test | 0 | 0.066204 | 0.109375 | -0.043171 |
| baseline_v31 | test | 1 | 0.178228 | 0.15625 | 0.021978 |
| baseline_v31 | test | 2 | 0.241456 | 0.265625 | -0.024169 |
| baseline_v31 | test | 3 | 0.219427 | 0.21875 | 0.000677 |
| baseline_v31 | test | 4 | 0.150442 | 0.0625 | 0.087942 |
| baseline_v31 | test | 5+ | 0.144242 | 0.1875 | -0.043258 |
| baseline_v31 | all | 0 | 0.063878 | 0.06891 | -0.005033 |
| baseline_v31 | all | 1 | 0.173687 | 0.185897 | -0.01221 |
| baseline_v31 | all | 2 | 0.238303 | 0.205929 | 0.032373 |
| baseline_v31 | all | 3 | 0.219754 | 0.223558 | -0.003803 |
| baseline_v31 | all | 4 | 0.153116 | 0.133814 | 0.019301 |
| baseline_v31 | all | 5+ | 0.151263 | 0.181891 | -0.030628 |
| p3g_learned_lambda_residual | validation | 0 | 0.061223 | 0.051724 | 0.009499 |
| p3g_learned_lambda_residual | validation | 1 | 0.168355 | 0.224138 | -0.055783 |
| p3g_learned_lambda_residual | validation | 2 | 0.234105 | 0.198276 | 0.035829 |
| p3g_learned_lambda_residual | validation | 3 | 0.219368 | 0.297414 | -0.078046 |
| p3g_learned_lambda_residual | validation | 4 | 0.155822 | 0.103448 | 0.052374 |
| p3g_learned_lambda_residual | validation | 5+ | 0.161127 | 0.125 | 0.036127 |
| p3g_learned_lambda_residual | test | 0 | 0.074008 | 0.109375 | -0.035367 |
| p3g_learned_lambda_residual | test | 1 | 0.190719 | 0.15625 | 0.034469 |
| p3g_learned_lambda_residual | test | 2 | 0.247614 | 0.265625 | -0.018011 |
| p3g_learned_lambda_residual | test | 3 | 0.216012 | 0.21875 | -0.002738 |
| p3g_learned_lambda_residual | test | 4 | 0.142483 | 0.0625 | 0.079983 |
| p3g_learned_lambda_residual | test | 5+ | 0.129164 | 0.1875 | -0.058336 |
| p3g_learned_lambda_residual | all | 0 | 0.057398 | 0.06891 | -0.011512 |
| p3g_learned_lambda_residual | all | 1 | 0.159129 | 0.185897 | -0.026768 |
| p3g_learned_lambda_residual | all | 2 | 0.224524 | 0.205929 | 0.018594 |
| p3g_learned_lambda_residual | all | 3 | 0.21542 | 0.223558 | -0.008137 |
| p3g_learned_lambda_residual | all | 4 | 0.1586 | 0.133814 | 0.024786 |
| p3g_learned_lambda_residual | all | 5+ | 0.184929 | 0.181891 | 0.003037 |

## Current Fixture Shadow Predictions

| match_date | home_team | away_team | lambda_home_v31 | lambda_away_v31 | lambda_home_p3g | lambda_away_p3g | raw_top_scoreline | p3g_top_scoreline | raw_expected_total_goals | p3g_expected_total_goals |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-06-28 | South Africa | Canada | 1.1917 | 1.0786 | 1.14713 | 1.00895 | 1-1 | 1-1 | 2.2703 | 2.15608 |
| 2026-06-29 | Brazil | Japan | 1.8578 | 0.9518 | 1.89674 | 0.845173 | 1-0 | 1-0 | 2.80956 | 2.74187 |
| 2026-06-29 | Germany | Paraguay | 2.1378 | 0.8456 | 2.3628 | 0.762982 | 2-0 | 2-0 | 2.98326 | 3.12545 |
| 2026-06-30 | Ivory Coast | Norway | 1.3662 | 1.1778 | 1.74646 | 1.12742 | 1-1 | 1-1 | 2.544 | 2.87386 |
| 2026-06-30 | France | Sweden | 2.1223 | 0.9068 | 2.69588 | 0.822834 | 2-0 | 2-0 | 3.02897 | 3.5177 |
| 2026-06-30 | Netherlands | Morocco | 1.5218 | 1.036 | 1.50593 | 0.892235 | 1-1 | 1-0 | 2.55779 | 2.39816 |
| 2026-07-01 | Belgium | Senegal | 1.4904 | 1.3077 | 1.56782 | 1.11447 | 1-1 | 1-1 | 2.79809 | 2.68228 |
| 2026-07-01 | England | DR Congo | 1.7888 | 0.8517 | 1.63982 | 0.757669 | 1-0 | 1-0 | 2.64047 | 2.39747 |
| 2026-07-01 | Mexico | Ecuador | 1.2447 | 1.284 | 1.09733 | 1.13428 | 1-1 | 1-1 | 2.5287 | 2.2316 |
| 2026-07-02 | Portugal | Croatia | 1.528 | 1.272 | 1.57664 | 1.10709 | 1-1 | 1-1 | 2.79999 | 2.68372 |
| 2026-07-02 | Spain | Austria | 2.0438 | 0.9135 | 1.95557 | 0.835527 | 2-0 | 1-0 | 2.95721 | 2.79104 |
| 2026-07-02 | United States | Bosnia and Herzegovina | 1.5451 | 1.1594 | 1.69037 | 1.04863 | 1-1 | 1-1 | 2.70449 | 2.73899 |
| 2026-07-03 | Argentina | Cape Verde | 2.0264 | 0.8097 | 2.05544 | 0.711344 | 2-0 | 2-0 | 2.83601 | 2.76669 |
| 2026-07-03 | Australia | Egypt | 1.268 | 1.1749 | 1.26827 | 1.06026 | 1-1 | 1-1 | 2.4429 | 2.32852 |
| 2026-07-03 | Switzerland | Algeria | 1.5872 | 1.1596 | 1.58134 | 1.03891 | 1-1 | 1-1 | 2.74679 | 2.62025 |
| 2026-07-04 | Colombia | Ghana | 1.8146 | 1.009 | 1.69149 | 0.892102 | 1-1 | 1-0 | 2.82357 | 2.58358 |

## Notes

- P3G uses XGBoost count:poisson with base_margin=log(lambda_v31), so it learns residual corrections rather than replacing Poisson v3.1 from scratch.
- P2F decision fields are excluded from the feature set and P3G does not change simulation or production endpoints.
- Static v31 rating features are included because Poisson v3.1 itself uses those ratings; this is tracked as baseline-consistent, not a new production promotion claim.
