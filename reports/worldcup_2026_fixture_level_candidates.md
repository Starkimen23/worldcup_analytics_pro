# World Cup 2026 Fixture-Level Candidate Audit

Offline audit only. These are paper-tracking candidates, not bets, not recommendations, and not realized edge.

## Summary

| metric | value |
| --- | --- |
| generated_at | 2026-06-28T23:14:32+00:00 |
| fixture_rows | 15 |
| candidate_rows | 19 |
| classification_counts | {'draw_edge': 8, 'multi_outcome_exposure': 4, 'favorite_edge': 3} |
| diagnostic_only | True |

## Fixture-Level Candidates

| match_date | fixture | candidate_outcomes | candidate_classification | p_home_model | p_draw_model | p_away_model | market_median_prob_home | market_median_prob_draw | market_median_prob_away | market_best_odds_home | market_best_odds_draw | market_best_odds_away | EV_home_best | EV_draw_best | EV_away_best |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-06-28 | South Africa vs Canada | draw | draw_edge | 0.111058 | 0.346819 | 0.542123 | 0.182573 | 0.279446 | 0.537981 | 5.65 | 3.8 | 1.88 | -0.37252 | 0.317912 | 0.019191 |
| 2026-06-29 | Brazil vs Japan | draw,away | multi_outcome_exposure | 0.374341 | 0.353621 | 0.272038 | 0.571827 | 0.250767 | 0.177406 | 1.75 | 3.95 | 5.6 | -0.344903 | 0.396804 | 0.52341 |
| 2026-06-29 | Germany vs Paraguay | draw | draw_edge | 0.563505 | 0.304199 | 0.132296 | 0.740851 | 0.173087 | 0.086062 | 1.38 | 5.7 | 11.5 | -0.222364 | 0.733935 | 0.521407 |
| 2026-06-30 | France vs Sweden | draw | draw_edge | 0.723846 | 0.218279 | 0.057876 | 0.771711 | 0.152138 | 0.076151 | 1.31 | 6.5 | 13.5 | -0.051762 | 0.418811 | -0.21868 |
| 2026-06-30 | Ivory Coast vs Norway | away | favorite_edge | 0.045649 | 0.223869 | 0.730482 | 0.252731 | 0.267955 | 0.479314 | 3.95 | 3.69 | 2.12 | -0.819687 | -0.173924 | 0.548622 |
| 2026-06-30 | Netherlands vs Morocco | draw,away | multi_outcome_exposure | 0.292298 | 0.364361 | 0.343341 | 0.445114 | 0.294561 | 0.260325 | 2.28 | 3.31 | 3.9 | -0.33356 | 0.206035 | 0.339028 |
| 2026-07-01 | Belgium vs Senegal | draw | draw_edge | 0.451082 | 0.343954 | 0.204964 | 0.447267 | 0.296493 | 0.25624 | 2.26 | 3.36 | 3.9 | 0.019444 | 0.155685 | -0.200639 |
| 2026-07-01 | England vs DR Congo | draw | draw_edge | 0.699815 | 0.231651 | 0.068534 | 0.775432 | 0.162076 | 0.062492 | 1.32 | 6.0 | 17.0 | -0.076244 | 0.389903 | 0.165079 |
| 2026-07-01 | Mexico vs Ecuador | home | favorite_edge | 0.556923 | 0.327843 | 0.115234 | 0.428575 | 0.318673 | 0.252751 | 2.36 | 3.15 | 3.95 | 0.314339 | 0.032706 | -0.544827 |
| 2026-07-02 | Portugal vs Croatia | draw | draw_edge | 0.469699 | 0.335202 | 0.195099 | 0.536523 | 0.26993 | 0.193547 | 1.88 | 3.65 | 5.24 | -0.116965 | 0.223485 | 0.022319 |
| 2026-07-02 | Spain vs Austria | draw | draw_edge | 0.658546 | 0.252338 | 0.089116 | 0.753755 | 0.175818 | 0.070427 | 1.33 | 5.7 | 14.5 | -0.124134 | 0.438327 | 0.29218 |
| 2026-07-02 | USA vs Bosnia & Herzegovina | draw | draw_edge | 0.705649 | 0.239743 | 0.054608 | 0.72023 | 0.185674 | 0.094096 | 1.42 | 5.3 | 10.0 | 0.002022 | 0.270637 | -0.45392 |
| 2026-07-03 | Australia vs Egypt | home,draw | multi_outcome_exposure | 0.325341 | 0.359339 | 0.315321 | 0.286601 | 0.327866 | 0.385533 | 3.6 | 3.06 | 2.62 | 0.171226 | 0.099576 | -0.173859 |
| 2026-07-03 | Switzerland vs Algeria | draw,away | multi_outcome_exposure | 0.385824 | 0.354397 | 0.259778 | 0.507018 | 0.276016 | 0.216966 | 1.99 | 3.65 | 4.6 | -0.232209 | 0.29355 | 0.194981 |
| 2026-07-04 | Colombia vs Ghana | home | favorite_edge | 0.730471 | 0.212565 | 0.056964 | 0.629044 | 0.242123 | 0.128833 | 1.65 | 4.05 | 7.8 | 0.205277 | -0.139111 | -0.555681 |

## Feature Dump

Feature dump CSV: `data\processed\backtests\worldcup_2026_candidate_feature_dump.csv`

Includes the 9 v4.1 features, feature quality fields, fixture IDs, kickoff, team order, neutral flag, bookmaker, and price mode for each candidate.

## Guardrails

- No production endpoints are called.
- No betting automation is generated.
- No ROI/profit is calculated for these future/current fixtures.
- `diagnostic_only=true` remains the interpretation frame.
