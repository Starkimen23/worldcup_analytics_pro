# Poisson v3.1 Goal Distribution Audit

## Decision

| metric | value |
| --- | --- |
| evaluated_matches | 1248 |
| selected_lambda_scale | 0.975 |
| selected_dixon_coles_rho | 0 |
| shadow_candidate_recommended | True |
| production_change_recommended | False |

## Current vs Candidate

| candidate | split | scoreline_log_loss | total_goals_l1 | exact_score_top1_accuracy | avg_pred_total_goals | avg_actual_total_goals | total_goal_bias | over_2_5_predicted_rate | over_2_5_actual_rate | btts_predicted_rate | btts_actual_rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| current_v31 | validation | 3.09346 | 0.282774 | 0.086207 | 2.76663 | 2.72414 | 0.042491 | 0.521026 | 0.525862 | 0.502686 | 0.478448 |
| lambda_scale_0.975_dc_rho_0.00 | validation | 3.09213 | 0.275651 | 0.090517 | 2.69746 | 2.72414 | -0.026675 | 0.50439 | 0.525862 | 0.490636 | 0.478448 |
| current_v31 | test | 2.86714 | 0.221195 | 0.09375 | 2.73738 | 2.6875 | 0.049883 | 0.514112 | 0.46875 | 0.503503 | 0.484375 |
| lambda_scale_0.975_dc_rho_0.00 | test | 2.86675 | 0.225725 | 0.09375 | 2.66895 | 2.6875 | -0.018552 | 0.497505 | 0.46875 | 0.491309 | 0.484375 |
| current_v31 | all | 3.24064 | 0.108927 | 0.101763 | 2.78063 | 2.91426 | -0.133635 | 0.524132 | 0.539263 | 0.501336 | 0.494391 |
| lambda_scale_0.975_dc_rho_0.00 | all | 3.24453 | 0.102891 | 0.103365 | 2.71111 | 2.91426 | -0.203151 | 0.507492 | 0.539263 | 0.489338 | 0.494391 |

## Top Validation Candidates

| candidate | lambda_scale | dixon_coles_rho | scoreline_log_loss | total_goals_l1 | over_2_5_brier | exact_score_top1_accuracy |
| --- | --- | --- | --- | --- | --- | --- |
| lambda_scale_0.975_dc_rho_0.00 | 0.975 | 0 | 3.09213 | 0.275651 | 0.250929 | 0.090517 |
| lambda_scale_0.950_dc_rho_0.00 | 0.95 | 0 | 3.09255 | 0.270142 | 0.25191 | 0.099138 |
| current_v31 | 1 | 0 | 3.09346 | 0.282774 | 0.250517 | 0.086207 |
| lambda_scale_0.925_dc_rho_0.00 | 0.925 | 0 | 3.09482 | 0.268742 | 0.25349 | 0.107759 |
| lambda_scale_1.025_dc_rho_0.00 | 1.025 | 0 | 3.09646 | 0.289799 | 0.250645 | 0.090517 |
| lambda_scale_0.975_dc_rho_-0.05 | 0.975 | -0.05 | 3.0985 | 0.297236 | 0.250929 | 0.081897 |
| lambda_scale_0.950_dc_rho_-0.05 | 0.95 | -0.05 | 3.09874 | 0.292096 | 0.25191 | 0.090517 |
| lambda_scale_0.900_dc_rho_0.00 | 0.9 | 0 | 3.09904 | 0.26716 | 0.255696 | 0.112069 |
| lambda_scale_1.000_dc_rho_-0.05 | 1 | -0.05 | 3.10002 | 0.303969 | 0.250517 | 0.081897 |
| lambda_scale_0.925_dc_rho_-0.05 | 0.925 | -0.05 | 3.10082 | 0.291042 | 0.25349 | 0.099138 |
| lambda_scale_1.050_dc_rho_0.00 | 1.05 | 0 | 3.10104 | 0.296677 | 0.25128 | 0.086207 |
| lambda_scale_1.025_dc_rho_-0.05 | 1.025 | -0.05 | 3.1032 | 0.310585 | 0.250645 | 0.090517 |

## Total Goals Calibration

| variant | split | bucket | predicted_rate | observed_rate | gap |
| --- | --- | --- | --- | --- | --- |
| current | validation | 0 | 0.064626 | 0.051724 | 0.012902 |
| current | validation | 1 | 0.175067 | 0.224138 | -0.049071 |
| current | validation | 2 | 0.239281 | 0.198276 | 0.041005 |
| current | validation | 3 | 0.219726 | 0.297414 | -0.077688 |
| current | validation | 4 | 0.152353 | 0.103448 | 0.048905 |
| current | validation | 5 | 0.085023 | 0.051724 | 0.033299 |
| current | validation | 6 | 0.039759 | 0.034483 | 0.005276 |
| current | validation | 7+ | 0.024165 | 0.038793 | -0.014628 |
| current | test | 0 | 0.066204 | 0.109375 | -0.043171 |
| current | test | 1 | 0.178228 | 0.15625 | 0.021978 |
| current | test | 2 | 0.241456 | 0.265625 | -0.024169 |
| current | test | 3 | 0.219427 | 0.21875 | 0.000677 |
| current | test | 4 | 0.150442 | 0.0625 | 0.087942 |
| current | test | 5 | 0.082983 | 0.09375 | -0.010767 |
| current | test | 6 | 0.038349 | 0.046875 | -0.008526 |
| current | test | 7+ | 0.02291 | 0.046875 | -0.023965 |
| selected_candidate | validation | 0 | 0.069156 | 0.051724 | 0.017432 |
| selected_candidate | validation | 1 | 0.182766 | 0.224138 | -0.041372 |
| selected_candidate | validation | 2 | 0.243688 | 0.198276 | 0.045412 |
| selected_candidate | validation | 3 | 0.21828 | 0.297414 | -0.079134 |
| selected_candidate | validation | 4 | 0.147629 | 0.103448 | 0.04418 |
| selected_candidate | validation | 5 | 0.080358 | 0.051724 | 0.028634 |
| selected_candidate | validation | 6 | 0.036651 | 0.034483 | 0.002168 |
| selected_candidate | validation | 7+ | 0.021474 | 0.038793 | -0.01732 |
| selected_candidate | test | 0 | 0.070814 | 0.109375 | -0.038561 |
| selected_candidate | test | 1 | 0.185954 | 0.15625 | 0.029704 |
| selected_candidate | test | 2 | 0.245727 | 0.265625 | -0.019898 |
| selected_candidate | test | 3 | 0.217814 | 0.21875 | -0.000936 |
| selected_candidate | test | 4 | 0.145659 | 0.0625 | 0.083159 |
| selected_candidate | test | 5 | 0.078365 | 0.09375 | -0.015385 |
| selected_candidate | test | 6 | 0.035322 | 0.046875 | -0.011553 |
| selected_candidate | test | 7+ | 0.020345 | 0.046875 | -0.02653 |

## Current Fixture Values

| match_date | home_team | away_team | expected_goals_home | expected_goals_away | total_expected_goals | prob_draw_poisson | most_likely_score | top_scoreline_probability |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-06-28 | South Africa | Canada | 1.1917 | 1.0786 | 2.2703 | 0.2853 | 1-1 | 0.1328 |
| 2026-06-29 | Brazil | Japan | 1.8578 | 0.9518 | 2.8096 | 0.2242 | 1-0 | 0.1119 |
| 2026-06-29 | Germany | Paraguay | 2.1378 | 0.8456 | 2.9834 | 0.1928 | 2-0 | 0.1157 |
| 2026-06-30 | Ivory Coast | Norway | 1.3662 | 1.1778 | 2.544 | 0.2659 | 1-1 | 0.1264 |
| 2026-06-30 | France | Sweden | 2.1223 | 0.9068 | 3.0291 | 0.197 | 2-0 | 0.1089 |
| 2026-06-30 | Netherlands | Morocco | 1.5218 | 1.036 | 2.5578 | 0.2571 | 1-1 | 0.1221 |
| 2026-07-01 | Belgium | Senegal | 1.4904 | 1.3077 | 2.7981 | 0.2517 | 1-1 | 0.1187 |
| 2026-07-01 | England | DR Congo | 1.7888 | 0.8517 | 2.6405 | 0.2291 | 1-0 | 0.1276 |
| 2026-07-01 | Mexico | Ecuador | 1.2447 | 1.284 | 2.5287 | 0.2682 | 1-1 | 0.1275 |
| 2026-07-02 | Portugal | Croatia | 1.528 | 1.272 | 2.8 | 0.2505 | 1-1 | 0.1182 |
| 2026-07-02 | Spain | Austria | 2.0438 | 0.9135 | 2.9573 | 0.2048 | 2-0 | 0.1085 |
| 2026-07-02 | United States | Bosnia and Herzegovina | 1.5451 | 1.1594 | 2.7045 | 0.2524 | 1-1 | 0.1199 |
| 2026-07-03 | Argentina | Cape Verde | 2.0264 | 0.8097 | 2.8361 | 0.2024 | 2-0 | 0.1204 |
| 2026-07-03 | Australia | Egypt | 1.268 | 1.1749 | 2.4429 | 0.2734 | 1-1 | 0.1295 |
| 2026-07-03 | Switzerland | Algeria | 1.5872 | 1.1596 | 2.7468 | 0.249 | 1-1 | 0.118 |
| 2026-07-04 | Colombia | Ghana | 1.8146 | 1.009 | 2.8236 | 0.2293 | 1-1 | 0.1087 |

## Notes

- v3.1 remains the scoreline auxiliary for v4.1; this audit does not promote a new goal model.
- The candidate grid applies global lambda scaling plus Dixon-Coles low-score correlation.
- Historical metrics use current static ratings, so candidate promotion needs a rolling as-of audit.
