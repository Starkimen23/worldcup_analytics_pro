# World Cup 2026 EV Candidate Sanity Audit

This is an offline model-risk audit for paper tracking candidates. It does not recommend bets and does not declare realized edge.

## Executive Summary

| metric | value |
| --- | --- |
| generated_at | 2026-06-28T23:00:29+00:00 |
| total_candidates | 19 |
| grade_counts | {'A': 15, 'B': 4} |
| robust_candidates | 19 |
| best_only_candidates | 0 |
| candidates_rejected | 0 |
| main_risk | underdog_probability_high |
| diagnostic_only | True |

## Top Candidates

| fixture | outcome | model_prob | odds_best | EV_best | EV_median | candidate_grade | flags |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Germany vs Paraguay | draw | 0.304199 | 5.7 | 0.733935 | 0.613777 | A |  |
| Brazil vs Japan | draw | 0.353621 | 3.95 | 0.396804 | 0.326079 | A |  |
| Spain vs Austria | draw | 0.252338 | 5.7 | 0.438327 | 0.324775 | A |  |
| France vs Sweden | draw | 0.218279 | 6.5 | 0.418811 | 0.309672 | A |  |
| England vs DR Congo | draw | 0.231651 | 6.0 | 0.389903 | 0.297243 | A |  |
| Mexico vs Ecuador | home | 0.556923 | 2.36 | 0.314339 | 0.253077 | A |  |
| Netherlands vs Morocco | away | 0.343341 | 3.9 | 0.339028 | 0.236026 | A |  |
| Switzerland vs Algeria | draw | 0.354397 | 3.65 | 0.29355 | 0.212038 | A |  |
| USA vs Bosnia & Herzegovina | draw | 0.239743 | 5.3 | 0.270637 | 0.198714 | A |  |
| Portugal vs Croatia | draw | 0.335202 | 3.65 | 0.223485 | 0.173205 | A |  |
| Netherlands vs Morocco | draw | 0.364361 | 3.31 | 0.206035 | 0.165956 | A |  |
| Colombia vs Ghana | home | 0.730471 | 1.65 | 0.205277 | 0.124925 | A |  |
| Belgium vs Senegal | draw | 0.343954 | 3.36 | 0.155685 | 0.100653 | A |  |
| Australia vs Egypt | home | 0.325341 | 3.6 | 0.171226 | 0.073624 | A |  |
| Australia vs Egypt | draw | 0.359339 | 3.06 | 0.099576 | 0.042082 | A |  |
| Ivory Coast vs Norway | away | 0.730482 | 2.12 | 0.548622 | 0.460964 | B | missing_or_fallback_features |
| Brazil vs Japan | away | 0.272038 | 5.6 | 0.52341 | 0.414595 | B | underdog_probability_high |
| South Africa vs Canada | draw | 0.346819 | 3.8 | 0.317912 | 0.179185 | B | best_price_outlier |
| Switzerland vs Algeria | away | 0.259778 | 4.6 | 0.194981 | 0.117047 | B | underdog_probability_high |

## Feature Audit

| metric | value |
| --- | --- |
| low_feature_quality | 0 |
| missing_or_fallback_features | 1 |
| missing_critical_features | 0 |
| extreme_elo_diff | 0 |
| extreme_form_diff | 0 |
| extreme_rest_diff | 0 |

## Market Audit

| metric | value |
| --- | --- |
| bookmakers_detected_max | 57 |
| candidate_bookmakers | {'market_best': 19} |
| best_price_outlier | 1 |
| best_only_candidate | 0 |
| weak_market_support | 0 |
| low_bookmaker_count | 0 |

## Actionable Conclusion

- Paper track all candidates for process data.
- Paper track only A/B for primary monitoring.
- Manual review C candidates before trusting them.
- Ignore D/REJECT for signal interpretation unless manual review clears the issue.
- No realized ROI or final CLV is available for these future/current fixtures.
