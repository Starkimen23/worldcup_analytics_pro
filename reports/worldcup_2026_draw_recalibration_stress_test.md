# World Cup 2026 Draw Recalibration Stress Test

Offline research only. No bets are placed, no betting automation is created, and no production prediction endpoint is touched.

## Executive Summary

| metric | value |
| --- | --- |
| generated_at | 2026-06-29T00:03:09+00:00 |
| original_candidates | 19 |
| conservative_counts | {'primary': 14, 'watchlist': 4, 'excluded': 1} |
| raw_candidates | 19 |
| survive_global_draw_shrink | 8 |
| survive_segment_draw_shrink | 8 |
| final_primary_strict | 6 |
| final_watchlist | 1 |
| final_excluded | 12 |
| diagnostic_only | True |

## Draw Calibration

| metric | value |
| --- | --- |
| global_draw_overestimation_gap | 0.0826485911706847 |
| global_gap_source | calibration_segments:overall/all |
| platt_status | trained_platt_one_vs_rest_draw |
| fixtures_affected_by_draw_reduction | 16 |
| largest_draw_reduction | 0.101934 |
| leakage_check | ok |

### Segment Gaps

| segment_type | segment | n | observed_draw_rate | predicted_draw_rate | calibration_gap |
| --- | --- | --- | --- | --- | --- |
| draw_probability_bin | 0.00-0.20 | 5980 | 0.087793 | 0.137334 | 0.049541 |
| draw_probability_bin | 0.20-0.25 | 4457 | 0.15571 | 0.227119 | 0.071409 |
| draw_probability_bin | 0.25-0.30 | 6933 | 0.212174 | 0.277323 | 0.065149 |
| draw_probability_bin | 0.30-0.35 | 12489 | 0.247978 | 0.326349 | 0.078371 |
| draw_probability_bin | 0.35-0.40 | 14978 | 0.275404 | 0.37437 | 0.098967 |
| draw_probability_bin | 0.40-1.00 | 4634 | 0.288735 | 0.409886 | 0.121151 |
| elo_bucket | 0-50 | 10785 | 0.270561 | 0.372495 | 0.101934 |
| elo_bucket | 100-200 | 14590 | 0.242906 | 0.324547 | 0.081641 |
| elo_bucket | 200+ | 14233 | 0.15457 | 0.212796 | 0.058225 |
| elo_bucket | 50-100 | 9863 | 0.262395 | 0.360691 | 0.098296 |
| neutral | neutral | 13124 | 0.224169 | 0.292007 | 0.067838 |
| neutral | non_neutral | 36347 | 0.228575 | 0.316571 | 0.087996 |
| overall | all | 49471 | 0.227406 | 0.310055 | 0.082649 |
| tournament | major_tournament | 2495 | 0.226052 | 0.319029 | 0.092977 |
| tournament | other | 46976 | 0.227478 | 0.309578 | 0.0821 |

### Biggest Draw Reductions

| method | fixture | p_draw_raw | p_draw_adjusted | draw_reduction | draw_gap_source |
| --- | --- | --- | --- | --- | --- |
| segment_draw_shrink | Brazil vs Japan | 0.353621 | 0.251687 | 0.101934 | elo_bucket:0-50 |
| segment_draw_shrink | Netherlands vs Morocco | 0.364361 | 0.262427 | 0.101934 | elo_bucket:0-50 |
| segment_draw_shrink | Australia vs Egypt | 0.359339 | 0.260372 | 0.098967 | draw_probability_bin:0.35-0.40 |
| segment_draw_shrink | Switzerland vs Algeria | 0.354397 | 0.255431 | 0.098967 | draw_probability_bin:0.35-0.40 |
| segment_draw_shrink | Belgium vs Senegal | 0.343954 | 0.245658 | 0.098296 | elo_bucket:50-100 |
| segment_draw_shrink | Portugal vs Croatia | 0.335202 | 0.236906 | 0.098296 | elo_bucket:50-100 |
| conservative_draw_cap | Netherlands vs Morocco | 0.364361 | 0.267478 | 0.096883 | tournament:other:observed_plus_tolerance |
| draw_platt | Netherlands vs Morocco | 0.364361 | 0.269983 | 0.094378 | trained_platt_one_vs_rest_draw |
| draw_platt | Australia vs Egypt | 0.359339 | 0.265777 | 0.093561 | trained_platt_one_vs_rest_draw |
| draw_platt | Switzerland vs Algeria | 0.354397 | 0.261656 | 0.092742 | trained_platt_one_vs_rest_draw |
| draw_platt | Brazil vs Japan | 0.353621 | 0.26101 | 0.092611 | trained_platt_one_vs_rest_draw |
| conservative_draw_cap | Australia vs Egypt | 0.359339 | 0.267478 | 0.091861 | tournament:other:observed_plus_tolerance |
| draw_platt | South Africa vs Canada | 0.346819 | 0.255365 | 0.091454 | trained_platt_one_vs_rest_draw |
| draw_platt | Belgium vs Senegal | 0.343954 | 0.252997 | 0.090957 | trained_platt_one_vs_rest_draw |
| draw_platt | Portugal vs Croatia | 0.335202 | 0.245793 | 0.089408 | trained_platt_one_vs_rest_draw |

## Candidate Stability

| fixture | outcome | raw_model_prob | adjusted_model_prob_segment | raw_EV | EV_segment | stability_class | final_status | downgrade_reason |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| South Africa vs Canada | draw | 0.346819 | 0.258823 | 0.31791219041459184 | -0.016474 | draw_sensitive_candidate | excluded | EV_or_edge_non_positive_after_calibration |
| Brazil vs Japan | draw | 0.353621 | 0.251687 | 0.39680365418309127 | -0.005836 | draw_sensitive_candidate | excluded | EV_or_edge_non_positive_after_calibration |
| Brazil vs Japan | away | 0.272038 | 0.314938 | 0.5234100314221954 | 0.763652 | non_draw_stable | primary_strict | survives_raw_global_and_segment_draw_shrink |
| Germany vs Paraguay | draw | 0.304199 | 0.216203 | 0.7339352450501175 | 0.232356 | stable_candidate | excluded | original_conservative_excluded |
| France vs Sweden | draw | 0.218279 | 0.130282 | 0.4188109739933077 | -0.153166 | draw_sensitive_candidate | excluded | EV_or_edge_non_positive_after_calibration |
| Ivory Coast vs Norway | away | 0.730482 | 0.813303 | 0.5486222555245905 | 0.724202 | non_draw_stable | primary_strict | survives_raw_global_and_segment_draw_shrink |
| Netherlands vs Morocco | draw | 0.364361 | 0.262427 | 0.2060354923392418 | -0.131366 | draw_sensitive_candidate | excluded | EV_or_edge_non_positive_after_calibration |
| Netherlands vs Morocco | away | 0.343341 | 0.3984 | 0.33902828070583535 | 0.553761 | non_draw_stable | primary_strict | survives_raw_global_and_segment_draw_shrink |
| Belgium vs Senegal | draw | 0.343954 | 0.245658 | 0.1556854179901641 | -0.174589 | draw_sensitive_candidate | excluded | EV_or_edge_non_positive_after_calibration |
| England vs DR Congo | draw | 0.231651 | 0.143654 | 0.38990308202291857 | -0.138076 | draw_sensitive_candidate | excluded | EV_or_edge_non_positive_after_calibration |
| Mexico vs Ecuador | home | 0.556923 | 0.629834 | 0.314339006768948 | 0.486408 | non_draw_stable | primary_strict | survives_raw_global_and_segment_draw_shrink |
| Portugal vs Croatia | draw | 0.335202 | 0.236906 | 0.22348547927915274 | -0.135295 | draw_sensitive_candidate | excluded | EV_or_edge_non_positive_after_calibration |
| Spain vs Austria | draw | 0.252338 | 0.164342 | 0.4383272265014715 | -0.063252 | draw_sensitive_candidate | excluded | EV_or_edge_non_positive_after_calibration |
| USA vs Bosnia & Herzegovina | draw | 0.239743 | 0.151746 | 0.27063686938275966 | -0.195744 | draw_sensitive_candidate | excluded | EV_or_edge_non_positive_after_calibration |
| Australia vs Egypt | draw | 0.359339 | 0.260372 | 0.09957603929592329 | -0.203262 | draw_sensitive_candidate | excluded | EV_or_edge_non_positive_after_calibration |
| Australia vs Egypt | home | 0.325341 | 0.375598 | 0.17122618284664792 | 0.352152 | non_draw_stable | primary_strict | survives_raw_global_and_segment_draw_shrink |
| Switzerland vs Algeria | draw | 0.354397 | 0.255431 | 0.29354962877465773 | -0.067678 | draw_sensitive_candidate | excluded | EV_or_edge_non_positive_after_calibration |
| Switzerland vs Algeria | away | 0.259778 | 0.299601 | 0.19498063634963203 | 0.378163 | non_draw_stable | watchlist | original_conservative_watchlist |
| Colombia vs Ghana | home | 0.730471 | 0.812102 | 0.20527699243374276 | 0.339968 | non_draw_stable | primary_strict | survives_raw_global_and_segment_draw_shrink |

## Draw Candidates

| metric | value |
| --- | --- |
| draw_final_status_counts | {'excluded': 12} |
| draw_primary_strict | 0 |
| draw_watchlist | 0 |
| draw_excluded | 12 |

| fixture | outcome | raw_model_prob | adjusted_model_prob_segment | raw_EV | EV_segment | stability_class | final_status | downgrade_reason |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| South Africa vs Canada | draw | 0.346819 | 0.258823 | 0.31791219041459184 | -0.016474 | draw_sensitive_candidate | excluded | EV_or_edge_non_positive_after_calibration |
| Brazil vs Japan | draw | 0.353621 | 0.251687 | 0.39680365418309127 | -0.005836 | draw_sensitive_candidate | excluded | EV_or_edge_non_positive_after_calibration |
| Germany vs Paraguay | draw | 0.304199 | 0.216203 | 0.7339352450501175 | 0.232356 | stable_candidate | excluded | original_conservative_excluded |
| France vs Sweden | draw | 0.218279 | 0.130282 | 0.4188109739933077 | -0.153166 | draw_sensitive_candidate | excluded | EV_or_edge_non_positive_after_calibration |
| Netherlands vs Morocco | draw | 0.364361 | 0.262427 | 0.2060354923392418 | -0.131366 | draw_sensitive_candidate | excluded | EV_or_edge_non_positive_after_calibration |
| Belgium vs Senegal | draw | 0.343954 | 0.245658 | 0.1556854179901641 | -0.174589 | draw_sensitive_candidate | excluded | EV_or_edge_non_positive_after_calibration |
| England vs DR Congo | draw | 0.231651 | 0.143654 | 0.38990308202291857 | -0.138076 | draw_sensitive_candidate | excluded | EV_or_edge_non_positive_after_calibration |
| Portugal vs Croatia | draw | 0.335202 | 0.236906 | 0.22348547927915274 | -0.135295 | draw_sensitive_candidate | excluded | EV_or_edge_non_positive_after_calibration |
| Spain vs Austria | draw | 0.252338 | 0.164342 | 0.4383272265014715 | -0.063252 | draw_sensitive_candidate | excluded | EV_or_edge_non_positive_after_calibration |
| USA vs Bosnia & Herzegovina | draw | 0.239743 | 0.151746 | 0.27063686938275966 | -0.195744 | draw_sensitive_candidate | excluded | EV_or_edge_non_positive_after_calibration |
| Australia vs Egypt | draw | 0.359339 | 0.260372 | 0.09957603929592329 | -0.203262 | draw_sensitive_candidate | excluded | EV_or_edge_non_positive_after_calibration |
| Switzerland vs Algeria | draw | 0.354397 | 0.255431 | 0.29354962877465773 | -0.067678 | draw_sensitive_candidate | excluded | EV_or_edge_non_positive_after_calibration |

## Non-Draw Candidates

| fixture | outcome | raw_EV | EV_segment | EV_change_segment_vs_raw | stability_class | final_status |
| --- | --- | --- | --- | --- | --- | --- |
| Brazil vs Japan | away | 0.5234100314221954 | 0.763652 | 0.240242 | non_draw_stable | primary_strict |
| Ivory Coast vs Norway | away | 0.5486222555245905 | 0.724202 | 0.17558 | non_draw_stable | primary_strict |
| Netherlands vs Morocco | away | 0.33902828070583535 | 0.553761 | 0.214733 | non_draw_stable | primary_strict |
| Mexico vs Ecuador | home | 0.314339006768948 | 0.486408 | 0.172069 | non_draw_stable | primary_strict |
| Australia vs Egypt | home | 0.17122618284664792 | 0.352152 | 0.180926 | non_draw_stable | primary_strict |
| Switzerland vs Algeria | away | 0.19498063634963203 | 0.378163 | 0.183182 | non_draw_stable | watchlist |
| Colombia vs Ghana | home | 0.20527699243374276 | 0.339968 | 0.134691 | non_draw_stable | primary_strict |

## Multi-Outcome Fixtures

| metric | value |
| --- | --- |
| multi_outcome_fixtures_before | 4 |
| max_primary_strict_per_fixture_after | 1 |
| demoted_secondary_primary_conflicts | 0 |

_No primary_strict conflicts after recalibration._

## Actionable Conclusion

- `primary_strict` is the paper-tracking list after draw recalibration stress.
- `watchlist` remains useful for observation, not signal interpretation.
- `excluded` should not be interpreted as a value signal after calibration.
- No ROI/profit is reported for future fixtures.
- diagnostic_only=true.
