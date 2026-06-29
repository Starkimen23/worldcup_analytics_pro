# World Cup 2026 Draw Edge Calibration Audit

Offline audit only. Draw candidates are paper-tracking signals, not bets or realized edge.

## Summary

| metric | value |
| --- | --- |
| generated_at | 2026-06-28T23:24:23+00:00 |
| draw_candidates | 12 |
| draw_edge_classes | {'moderate': 8, 'aggressive': 3, 'extreme': 1} |
| draw_calibration_bad_rows | 12 |
| historical_rows | 49471 |
| diagnostic_only | True |

## Draw Candidates

| match_date | fixture | p_home_model | p_draw_model | p_away_model | market_median_prob_home | market_median_prob_draw | market_median_prob_away | draw_edge | draw_edge_class | confidence_adjustment |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-06-28 | South Africa vs Canada | 0.111058 | 0.346819 | 0.542123 | 0.182573 | 0.279446 | 0.537981 | 0.067373 | moderate | lower_confidence |
| 2026-06-29 | Brazil vs Japan | 0.374341 | 0.353621 | 0.272038 | 0.571827 | 0.250767 | 0.177406 | 0.102854 | aggressive | lower_confidence |
| 2026-06-29 | Germany vs Paraguay | 0.563505 | 0.304199 | 0.132296 | 0.740851 | 0.173087 | 0.086062 | 0.131112 | extreme | lower_confidence |
| 2026-06-30 | France vs Sweden | 0.723846 | 0.218279 | 0.057876 | 0.771711 | 0.152138 | 0.076151 | 0.066141 | moderate | lower_confidence |
| 2026-06-30 | Netherlands vs Morocco | 0.292298 | 0.364361 | 0.343341 | 0.445114 | 0.294561 | 0.260325 | 0.0698 | moderate | lower_confidence |
| 2026-07-01 | Belgium vs Senegal | 0.451082 | 0.343954 | 0.204964 | 0.447267 | 0.296493 | 0.25624 | 0.047461 | moderate | lower_confidence |
| 2026-07-01 | England vs DR Congo | 0.699815 | 0.231651 | 0.068534 | 0.775432 | 0.162076 | 0.062492 | 0.069575 | moderate | lower_confidence |
| 2026-07-02 | Portugal vs Croatia | 0.469699 | 0.335202 | 0.195099 | 0.536523 | 0.26993 | 0.193547 | 0.065272 | moderate | lower_confidence |
| 2026-07-02 | Spain vs Austria | 0.658546 | 0.252338 | 0.089116 | 0.753755 | 0.175818 | 0.070427 | 0.07652 | aggressive | lower_confidence |
| 2026-07-02 | USA vs Bosnia & Herzegovina | 0.705649 | 0.239743 | 0.054608 | 0.72023 | 0.185674 | 0.094096 | 0.054069 | moderate | lower_confidence |
| 2026-07-03 | Australia vs Egypt | 0.325341 | 0.359339 | 0.315321 | 0.286601 | 0.327866 | 0.385533 | 0.031472 | moderate | lower_confidence |
| 2026-07-03 | Switzerland vs Algeria | 0.385824 | 0.354397 | 0.259778 | 0.507018 | 0.276016 | 0.216966 | 0.078381 | aggressive | lower_confidence |

## Historical Draw Calibration

| segment_type | segment | n | draw_brier | draw_ece | observed_draw_rate | predicted_draw_rate | calibration_gap |
| --- | --- | --- | --- | --- | --- | --- | --- |
| elo_bucket | 0-50 | 10785 | 0.207057 | 0.101934 | 0.270561 | 0.372495 | 0.101934 |
| elo_bucket | 100-200 | 14590 | 0.190003 | 0.081641 | 0.242906 | 0.324547 | 0.081641 |
| elo_bucket | 200+ | 14233 | 0.129542 | 0.058225 | 0.15457 | 0.212796 | 0.058225 |
| elo_bucket | 50-100 | 9863 | 0.202226 | 0.098296 | 0.262395 | 0.360691 | 0.098296 |
| neutral | neutral | 13124 | 0.175572 | 0.067838 | 0.224169 | 0.292007 | 0.067838 |
| neutral | non_neutral | 36347 | 0.179915 | 0.087996 | 0.228575 | 0.316571 | 0.087996 |
| tournament | major_tournament | 2495 | 0.183506 | 0.092977 | 0.226052 | 0.319029 | 0.092977 |
| tournament | other | 46976 | 0.178511 | 0.0821 | 0.227478 | 0.309578 | 0.0821 |
| draw_probability_bin | 0.00-0.20 | 5980 | 0.081333 | 0.049541 | 0.087793 | 0.137334 | 0.049541 |
| draw_probability_bin | 0.20-0.25 | 4457 | 0.136572 | 0.071409 | 0.15571 | 0.227119 | 0.071409 |
| draw_probability_bin | 0.25-0.30 | 6933 | 0.171306 | 0.065149 | 0.212174 | 0.277323 | 0.065149 |
| draw_probability_bin | 0.30-0.35 | 12489 | 0.192621 | 0.078371 | 0.247978 | 0.326349 | 0.078371 |
| draw_probability_bin | 0.35-0.40 | 14978 | 0.20935 | 0.098967 | 0.275404 | 0.37437 | 0.098967 |
| draw_probability_bin | 0.40-1.00 | 4634 | 0.220019 | 0.121151 | 0.288735 | 0.409886 | 0.121151 |
| overall | all | 49471 | 0.178763 | 0.082649 | 0.227406 | 0.310055 | 0.082649 |

## Interpretation

- Positive `draw_edge` means model draw probability is above no-vig market median probability.
- `mild`, `moderate`, `aggressive`, and `extreme` describe size of disagreement, not recommendation strength.
- If historical calibration gap is poor in similar segments, confidence is lowered.
- No ROI/profit is calculated for future fixtures.
