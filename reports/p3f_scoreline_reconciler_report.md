# P3F Scoreline Reconciler Audit

## Decision

| metric | value |
| --- | --- |
| model_version | p3f_2026_06_29 |
| evaluated_matches | 1248 |
| selected_alpha | 0.25 |
| selected_beta | -0.05 |
| production_viable_candidate_count | 0 |
| promote_to_shadow | True |
| promote_to_production | False |
| production_change_recommended | False |
| reason | P3F remains shadow/research because failed guardrails: test_scoreline_log_loss_not_worse, total_goals_bias_guardrail, over_2_5_gap_guardrail, draw_bucket_winner_unlocked_when_v4_1_has_draw_winners |

## Guardrails

| check | passed |
| --- | --- |
| validation_scoreline_log_loss_improves | True |
| test_scoreline_log_loss_not_worse | False |
| global_scoreline_log_loss_improves_vs_poisson_v31 | True |
| exact_score_top1_guardrail | True |
| total_goals_bias_guardrail | False |
| over_2_5_gap_guardrail | False |
| bucket_l1_closer_to_v4_1 | True |
| draw_bucket_winner_unlocked_when_v4_1_has_draw_winners | False |
| p2f_simulation_separation_ok | True |

## Raw Poisson vs P3F

| variant | split | alpha | beta | scoreline_log_loss | exact_score_top1_accuracy | avg_pred_total_goals | avg_actual_total_goals | total_goal_bias | over_2_5_predicted_rate | over_2_5_actual_rate | over_2_5_gap_abs | avg_bucket_l1_to_v4 | target_draw_bucket_winner_count | raw_draw_bucket_winner_count | reconciled_draw_bucket_winner_count |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| poisson_v31_raw | validation | 0 | 0 | 3.09346 | 0.086207 | 2.76656 | 2.72414 | 0.04242 | 0.521026 | 0.525862 | 0.004836 | 0.288086 | 30 | 0 | 0 |
| p3f_alpha_0.25_beta_-0.050 | validation | 0.25 | -0.05 | 3.07953 | 0.099138 | 2.61882 | 2.72414 | -0.105321 | 0.483602 | 0.525862 | 0.04226 | 0.216065 | 30 | 0 | 0 |
| poisson_v31_raw | test | 0 | 0 | 2.86714 | 0.09375 | 2.73733 | 2.6875 | 0.049826 | 0.514112 | 0.46875 | 0.045362 | 0.249478 | 8 | 0 | 0 |
| p3f_alpha_0.25_beta_-0.050 | test | 0.25 | -0.05 | 2.88836 | 0.125 | 2.59362 | 2.6875 | -0.093877 | 0.477385 | 0.46875 | 0.008635 | 0.187108 | 8 | 0 | 0 |
| poisson_v31_raw | all | 0 | 0 | 3.24064 | 0.101763 | 2.78054 | 2.91426 | -0.133721 | 0.524132 | 0.539263 | 0.015131 | 0.338908 | 173 | 0 | 0 |
| p3f_alpha_0.25_beta_-0.050 | all | 0.25 | -0.05 | 3.23379 | 0.103365 | 2.62638 | 2.91426 | -0.287884 | 0.485278 | 0.539263 | 0.053985 | 0.254181 | 173 | 0 | 0 |

## Top Validation Candidates

| variant | alpha | beta | scoreline_log_loss | exact_score_top1_accuracy | total_goal_bias | over_2_5_gap_abs | avg_bucket_l1_to_v4 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| p3f_alpha_0.25_beta_-0.050 | 0.25 | -0.05 | 3.07953 | 0.099138 | -0.105321 | 0.04226 | 0.216065 |
| p3f_alpha_0.25_beta_-0.025 | 0.25 | -0.025 | 3.08001 | 0.090517 | -0.04336 | 0.027588 | 0.216065 |
| p3f_alpha_0.25_beta_-0.075 | 0.25 | -0.075 | 3.08055 | 0.116379 | -0.165568 | 0.056775 | 0.216065 |
| p3f_alpha_0.50_beta_-0.050 | 0.5 | -0.05 | 3.08102 | 0.107759 | -0.127462 | 0.050115 | 0.144043 |
| p3f_alpha_0.50_beta_-0.025 | 0.5 | -0.025 | 3.0815 | 0.090517 | -0.065462 | 0.035491 | 0.144043 |
| p3f_alpha_0.25_beta_0.000 | 0.25 | 0 | 3.08203 | 0.077586 | 0.020352 | 0.012776 | 0.216065 |
| p3f_alpha_0.50_beta_-0.075 | 0.5 | -0.075 | 3.08205 | 0.107759 | -0.187751 | 0.064572 | 0.144043 |
| p3f_alpha_0.25_beta_-0.100 | 0.25 | -0.1 | 3.08304 | 0.125 | -0.224136 | 0.071114 | 0.216065 |
| p3f_alpha_0.50_beta_0.000 | 0.5 | 0 | 3.08353 | 0.077586 | -0.001716 | 0.020715 | 0.144043 |
| p3f_alpha_0.50_beta_-0.100 | 0.5 | -0.1 | 3.08453 | 0.116379 | -0.246365 | 0.078843 | 0.144043 |
| p3f_alpha_0.25_beta_0.025 | 0.25 | 0.025 | 3.08565 | 0.077586 | 0.085852 | 0.002156 | 0.216065 |
| p3f_alpha_0.50_beta_0.025 | 0.5 | 0.025 | 3.08715 | 0.077586 | 0.063813 | 0.005808 | 0.144043 |

## Current Fixture Reconciliation

| match_date | home_team | away_team | raw_top_scoreline | reconciled_top_scoreline | raw_bucket_draw | target_v4_1_draw | reconciled_bucket_draw | raw_expected_total_goals | reconciled_expected_total_goals |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-06-28 | South Africa | Canada | 1-1 | 0-1 | 0.285303 | 0.346819 | 0.300682 | 2.2703 | 2.15081 |
| 2026-06-29 | Brazil | Japan | 1-0 | 1-1 | 0.224158 | 0.353621 | 0.256524 | 2.80956 | 2.6394 |
| 2026-06-29 | Germany | Paraguay | 2-0 | 2-0 | 0.192803 | 0.304199 | 0.220652 | 2.98326 | 2.81671 |
| 2026-06-30 | Ivory Coast | Norway | 1-1 | 0-1 | 0.265864 | 0.223869 | 0.255365 | 2.544 | 2.42718 |
| 2026-06-30 | France | Sweden | 2-0 | 2-0 | 0.197026 | 0.218279 | 0.202339 | 3.02897 | 2.89815 |
| 2026-06-30 | Netherlands | Morocco | 1-1 | 1-1 | 0.257084 | 0.364361 | 0.283903 | 2.55779 | 2.4108 |
| 2026-07-01 | Belgium | Senegal | 1-1 | 1-1 | 0.251709 | 0.343954 | 0.27477 | 2.79809 | 2.65101 |
| 2026-07-01 | England | DR Congo | 1-0 | 1-0 | 0.229097 | 0.231651 | 0.229735 | 2.64047 | 2.53242 |
| 2026-07-01 | Mexico | Ecuador | 1-1 | 1-1 | 0.26818 | 0.327843 | 0.283096 | 2.5287 | 2.39875 |
| 2026-07-02 | Portugal | Croatia | 1-1 | 1-1 | 0.250464 | 0.335202 | 0.271648 | 2.79999 | 2.65496 |
| 2026-07-02 | Spain | Austria | 2-0 | 1-0 | 0.204823 | 0.252338 | 0.216702 | 2.95721 | 2.81874 |
| 2026-07-02 | United States | Bosnia and Herzegovina | 1-1 | 1-0 | 0.252399 | 0.239743 | 0.249235 | 2.70449 | 2.59179 |
| 2026-07-03 | Argentina | Cape Verde | 2-0 | 1-0 | 0.202356 | 0.14323 | 0.187574 | 2.83601 | 2.74271 |
| 2026-07-03 | Australia | Egypt | 1-1 | 1-1 | 0.273376 | 0.359339 | 0.294866 | 2.4429 | 2.31263 |
| 2026-07-03 | Switzerland | Algeria | 1-1 | 1-1 | 0.248967 | 0.354397 | 0.275324 | 2.74679 | 2.59677 |
| 2026-07-04 | Colombia | Ghana | 1-1 | 1-0 | 0.229284 | 0.212565 | 0.225104 | 2.82357 | 2.71182 |

## Notes

- P3F uses v4.1 probabilities as scoreline bucket targets; it never reads P2F decision fields.
- P2F remains the served 1X2 decision layer for /predict/match only.
- Tournament simulation and scoreline sampling remain probability-driven, not decision-policy-driven.
- If P3F does not pass production guardrails, the next structural move is P3C lambda retraining with draw/goal-propensity features.
