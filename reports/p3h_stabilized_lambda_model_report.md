# P3H Stabilized Learned Lambda Model

## Decision

| metric | value |
| --- | --- |
| model_version | p3h_2026_06_29 |
| promote_to_shadow | True |
| promote_to_production | True |
| production_change_recommended | True |
| selected_gamma | 0.8 |
| selected_clip | 0.75 |
| selected_total_delta | -0.04 |
| selected_rho_strategy | global_regularized |
| reason | P3H passes shadow and production guardrails. |
| recommendation | P3H is production-eligible under the current guardrails. |

## Guardrails

| check | passed |
| --- | --- |
| rolling_mean_scoreline_log_loss_improves | True |
| material_fold_worse_count_ok | True |
| test_scoreline_log_loss_not_materially_worse | True |
| global_scoreline_log_loss_improves | True |
| total_goals_bias_improves | True |
| total_goals_bias_under_0_10 | True |
| over_2_5_guardrail_ok | True |
| exact_top1_at_or_above_baseline | True |
| one_x_two_log_loss_improves | True |
| tests_passed | True |
| p2f_untouched | True |

## Baseline vs P3G vs P3H

| variant | split | matches | scoreline_log_loss | exact_score_top1_accuracy | total_goals_bias | over_2_5_predicted_rate | over_2_5_actual_rate | over_2_5_gap_abs | one_x_two_log_loss | one_x_two_brier | draw_bucket_winner_count |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| baseline_v31 | validation | 232 | 3.09346 | 0.086207 | 0.04242 | 0.521026 | 0.525862 | 0.004836 | 0.976725 | 0.573719 | 0 |
| p3g_learned_lambda_residual | validation | 232 | 3.09109 | 0.112069 | 0.113866 | 0.536317 | 0.525862 | 0.010455 | 0.961192 | 0.567456 | 0 |
| p3h_stabilized_lambda_model | validation | 232 | 3.08453 | 0.125 | 0.028511 | 0.51678 | 0.525862 | 0.009083 | 0.967325 | 0.569939 | 0 |
| baseline_v31 | test | 64 | 2.86714 | 0.09375 | 0.049826 | 0.514112 | 0.46875 | 0.045362 | 0.942998 | 0.545457 | 0 |
| p3g_learned_lambda_residual | test | 64 | 2.88071 | 0.109375 | -0.056103 | 0.487659 | 0.46875 | 0.018909 | 0.950645 | 0.555852 | 0 |
| p3h_stabilized_lambda_model | test | 64 | 2.87698 | 0.109375 | -0.089673 | 0.479558 | 0.46875 | 0.010808 | 0.948454 | 0.553402 | 0 |
| baseline_v31 | all | 1248 | 3.24064 | 0.101763 | -0.133721 | 0.524132 | 0.539263 | 0.015131 | 1.0178 | 0.601372 | 0 |
| p3g_learned_lambda_residual | all | 1248 | 3.01774 | 0.125 | 0.052233 | 0.558948 | 0.539263 | 0.019686 | 0.89411 | 0.524196 | 0 |
| p3h_stabilized_lambda_model | all | 1248 | 3.06946 | 0.122596 | -0.082618 | 0.532335 | 0.539263 | 0.006928 | 0.924768 | 0.543093 | 0 |

## Rolling Origin

| split | validation_years | matches | baseline_scoreline_log_loss | scoreline_log_loss | scoreline_log_loss_delta_vs_v31 | exact_score_top1_accuracy | total_goals_bias | over_2_5_gap_abs | one_x_two_log_loss | draw_bucket_winner_count |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| fold_1 | 1982, 1986, 1990, 1991, 1994 | 234 | 3.0955 | 3.0543 | -0.041196 | 0.098291 | 0.08277 | 0.037905 | 1.01864 | 0 |
| fold_2 | 1995, 1998, 1999, 2002, 2003 | 218 | 3.45382 | 3.39226 | -0.061557 | 0.119266 | -0.334834 | 0.058147 | 1.05339 | 0 |
| fold_3 | 2006, 2007, 2010, 2011, 2014 | 256 | 2.97939 | 2.98069 | 0.001301 | 0.144531 | 0.198735 | 0.02152 | 0.933116 | 0 |
| fold_4 | 2015, 2018, 2019, 2022 | 232 | 3.06983 | 3.06074 | -0.009094 | 0.090517 | -0.045984 | 0.004603 | 0.967895 | 0 |

## Draw Calibration

| split | draw_bucket | matches | predicted_draw_rate | observed_draw_rate | gap |
| --- | --- | --- | --- | --- | --- |
| validation | high_draw_prob | 4 | 0.29407 | 0.5 | -0.20593 |
| validation | low_draw_prob | 70 | 0.18697 | 0.157143 | 0.029827 |
| validation | mid_draw_prob | 158 | 0.248078 | 0.177215 | 0.070863 |
| test | high_draw_prob | 3 | 0.285902 | 0 | 0.285902 |
| test | low_draw_prob | 13 | 0.190327 | 0 | 0.190327 |
| test | mid_draw_prob | 48 | 0.251945 | 0.3125 | -0.060555 |
| all | high_draw_prob | 22 | 0.293129 | 0.409091 | -0.115962 |
| all | low_draw_prob | 442 | 0.178504 | 0.149321 | 0.029183 |
| all | mid_draw_prob | 784 | 0.247861 | 0.227041 | 0.020821 |

## Segment Performance

| split | segment | bucket | matches | scoreline_log_loss | exact_score_top1_accuracy | total_goals_bias | over_2_5_gap_abs | one_x_two_log_loss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| validation | competition_type | major_tournament | 232 | 3.08453 | 0.125 | 0.028511 | 0.009083 | 0.967325 |
| validation | is_neutral_segment | neutral | 232 | 3.08453 | 0.125 | 0.028511 | 0.009083 | 0.967325 |
| validation | major_tournament | major_tournament | 232 | 3.08453 | 0.125 | 0.028511 | 0.009083 | 0.967325 |
| validation | strength_diff_bin | close_match | 80 | 3.03666 | 0.1 | 0.036177 | 0.022876 | 1.03718 |
| validation | strength_diff_bin | medium_match | 84 | 2.82861 | 0.154762 | 0.242855 | 0.014542 | 1.0023 |
| validation | strength_diff_bin | mismatch | 68 | 3.45697 | 0.117647 | -0.245286 | 0.039936 | 0.84193 |
| validation | expected_total_goals_bin | high_total | 38 | 3.17686 | 0.131579 | -0.151578 | 0.020586 | 0.802041 |
| validation | expected_total_goals_bin | low_total | 7 | 2.35169 | 0.285714 | 0.563488 | 0.178586 | 1.04087 |
| validation | expected_total_goals_bin | mid_total | 187 | 3.0932 | 0.117647 | 0.045081 | 0.01377 | 0.998159 |
| validation | xg_coverage_segment | xg_available | 60 | 2.91797 | 0.133333 | 0.093569 | 0.020466 | 0.997708 |
| validation | xg_coverage_segment | xg_missing | 172 | 3.14262 | 0.122093 | 0.005816 | 0.01939 | 0.956726 |
| test | competition_type | major_tournament | 64 | 2.87698 | 0.109375 | -0.089673 | 0.010808 | 0.948454 |
| test | is_neutral_segment | neutral | 64 | 2.87698 | 0.109375 | -0.089673 | 0.010808 | 0.948454 |
| test | major_tournament | major_tournament | 64 | 2.87698 | 0.109375 | -0.089673 | 0.010808 | 0.948454 |
| test | strength_diff_bin | close_match | 21 | 3.00254 | 0.047619 | -0.37807 | 0.062154 | 0.938669 |
| test | strength_diff_bin | medium_match | 23 | 2.70172 | 0.086957 | 0.177611 | 0.027078 | 1.00907 |
| test | strength_diff_bin | mismatch | 20 | 2.9467 | 0.2 | -0.094233 | 0.068706 | 0.889023 |
| test | expected_total_goals_bin | high_total | 4 | 3.16255 | 0 | -0.18456 | 0.091217 | 0.801926 |
| test | expected_total_goals_bin | low_total | 2 | 2.57762 | 0 | -0.326426 | 0.129816 | 0.851647 |
| test | expected_total_goals_bin | mid_total | 58 | 2.86761 | 0.12069 | -0.074965 | 0.010111 | 0.961898 |
| test | xg_coverage_segment | xg_available | 59 | 2.91911 | 0.084746 | -0.1199 | 0.009217 | 0.971039 |
| test | xg_coverage_segment | xg_missing | 5 | 2.37986 | 0.4 | 0.267006 | 0.247094 | 0.681957 |
| all | competition_type | major_tournament | 1248 | 3.06946 | 0.122596 | -0.082618 | 0.006928 | 0.924768 |
| all | is_neutral_segment | neutral | 1248 | 3.06946 | 0.122596 | -0.082618 | 0.006928 | 0.924768 |
| all | major_tournament | major_tournament | 1248 | 3.06946 | 0.122596 | -0.082618 | 0.006928 | 0.924768 |
| all | strength_diff_bin | close_match | 472 | 3.1444 | 0.112288 | -0.098877 | 0.005395 | 0.985318 |
| all | strength_diff_bin | medium_match | 462 | 2.97012 | 0.132035 | -0.007676 | 0.003717 | 0.9676 |
| all | strength_diff_bin | mismatch | 314 | 3.10297 | 0.124204 | -0.168443 | 0.013956 | 0.770731 |
| all | expected_total_goals_bin | high_total | 300 | 3.34819 | 0.11 | -0.554561 | 0.081024 | 0.658212 |
| all | expected_total_goals_bin | low_total | 39 | 3.17406 | 0.179487 | 0.040884 | 0.103698 | 1.17584 |
| all | expected_total_goals_bin | mid_total | 909 | 2.97298 | 0.124312 | 0.06784 | 0.01278 | 1.00197 |
| all | xg_coverage_segment | xg_available | 219 | 2.87914 | 0.123288 | 0.048831 | 0.018395 | 1.04173 |
| all | xg_coverage_segment | xg_missing | 1029 | 3.10996 | 0.122449 | -0.110594 | 0.012317 | 0.899876 |

## Fixture Shadow Predictions

| match_date | home_team | away_team | lambda_home_v31 | lambda_away_v31 | lambda_home_p3g | lambda_away_p3g | lambda_home_p3h | lambda_away_p3h | p3h_top_scoreline | p3h_expected_total_goals | p3h_over_2_5 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-06-28 | South Africa | Canada | 1.1917 | 1.0786 | 1.14713 | 1.00895 | 1.13302 | 1.00226 | 1-0 | 2.13528 | 0.359886 |
| 2026-06-29 | Brazil | Japan | 1.8578 | 0.9518 | 1.89674 | 0.845173 | 1.85149 | 0.84836 | 1-0 | 2.69981 | 0.506335 |
| 2026-06-29 | Germany | Paraguay | 2.1378 | 0.8456 | 2.3628 | 0.762982 | 2.27012 | 0.763412 | 2-0 | 3.0333 | 0.58427 |
| 2026-06-30 | Ivory Coast | Norway | 1.3662 | 1.1778 | 1.74646 | 1.12742 | 1.62984 | 1.1148 | 1-1 | 2.74463 | 0.517246 |
| 2026-06-30 | France | Sweden | 2.1223 | 0.9068 | 2.69588 | 0.822834 | 2.51904 | 0.822368 | 2-0 | 3.34084 | 0.648799 |
| 2026-06-30 | Netherlands | Morocco | 1.5218 | 1.036 | 1.50593 | 0.892235 | 1.47921 | 0.901093 | 1-0 | 2.3803 | 0.425136 |
| 2026-07-01 | Belgium | Senegal | 1.4904 | 1.3077 | 1.56782 | 1.11447 | 1.52129 | 1.1279 | 1-1 | 2.64918 | 0.493847 |
| 2026-07-01 | England | DR Congo | 1.7888 | 0.8517 | 1.63982 | 0.757669 | 1.63555 | 0.760248 | 1-0 | 2.39578 | 0.429191 |
| 2026-07-01 | Mexico | Ecuador | 1.2447 | 1.284 | 1.09733 | 1.13428 | 1.10305 | 1.13973 | 1-1 | 2.24278 | 0.388735 |
| 2026-07-02 | Portugal | Croatia | 1.528 | 1.272 | 1.57664 | 1.10709 | 1.53576 | 1.11573 | 1-1 | 2.65148 | 0.494418 |
| 2026-07-02 | Spain | Austria | 2.0438 | 0.9135 | 1.95557 | 0.835527 | 1.93384 | 0.833728 | 1-0 | 2.76751 | 0.522777 |
| 2026-07-02 | United States | Bosnia and Herzegovina | 1.5451 | 1.1594 | 1.69037 | 1.04863 | 1.62739 | 1.04872 | 1-1 | 2.6761 | 0.500504 |
| 2026-07-03 | Argentina | Cape Verde | 2.0264 | 0.8097 | 2.05544 | 0.711344 | 2.00902 | 0.715554 | 1-0 | 2.72449 | 0.512371 |
| 2026-07-03 | Australia | Egypt | 1.268 | 1.1749 | 1.26827 | 1.06026 | 1.2431 | 1.06082 | 1-1 | 2.30393 | 0.405002 |
| 2026-07-03 | Switzerland | Algeria | 1.5872 | 1.1596 | 1.58134 | 1.03891 | 1.55118 | 1.04097 | 1-0 | 2.59214 | 0.479597 |
| 2026-07-04 | Colombia | Ghana | 1.8146 | 1.009 | 1.69149 | 0.892102 | 1.68146 | 0.896239 | 1-0 | 2.57768 | 0.475957 |

## Notes

- P3H does not touch P2F served 1X2 decisions; it now supplies production scorelines, goal totals, Over/Under and tournament scoreline simulation.
- Rolling folds retrain the P3G residual model using only matches before each fold, then apply the P3H shrinkage/calibration grid to the fold.
- Gamma 0 is the Poisson v3.1 anchor; gamma 1 with a high clip is the P3G endpoint.
