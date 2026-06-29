# World Cup 2026 Multi-Outcome Exposure Audit

Offline audit only. Multi-outcome exposure is a model-risk view, not a betting instruction.

## Summary

| metric | value |
| --- | --- |
| generated_at | 2026-06-28T23:24:23+00:00 |
| multi_outcome_fixtures | 4 |
| exposure_types | {'draw_plus_underdog': 4} |
| primary_conservative_candidates | 14 |
| watchlist_candidates | 4 |
| excluded_candidates | 1 |
| diagnostic_only | True |

## Multi-Outcome Fixtures

| research_fixture_id | source_fixture_id | match_date | kickoff_utc | fixture | candidate_outcomes | candidate_count | market_favorite | sum_model_prob_candidates | sum_market_median_prob_candidates | exposure_type | best_EV_median_in_fixture | diagnostic_only |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| wc2026_odds_e0d348b296c51f9d | 4f3d72fba877939d36a5315618184093 | 2026-06-29 | 2026-06-29T17:00:00+00:00 | Brazil vs Japan | draw,away | 2 | home | 0.625659 | 0.428173 | draw_plus_underdog | 0.533419 | True |
| wc2026_odds_de9760e8ee7d735c | 5a34afe2de99513ba48360b983cfe80c | 2026-06-30 | 2026-06-30T01:00:00+00:00 | Netherlands vs Morocco | draw,away | 2 | home | 0.707702 | 0.554886 | draw_plus_underdog | 0.318894 | True |
| wc2026_odds_80d3a6cea78a7b31 | fb270a3dac2b682c861bd674a5ff4a04 | 2026-07-03 | 2026-07-03T18:00:00+00:00 | Australia vs Egypt | home,draw | 2 | away | 0.684679 | 0.614467 | draw_plus_underdog | 0.13517 | True |
| wc2026_odds_c14cd7191a3f6f9e | c17fe2e46190d7ab6af01504ff240e82 | 2026-07-03 | 2026-07-03T03:00:00+00:00 | Switzerland vs Algeria | draw,away | 2 | home | 0.614176 | 0.492982 | draw_plus_underdog | 0.283972 | True |

## Conservative Candidate Split

| match_date | fixture | outcome | candidate_grade | EV_median | risk_adjusted_EV_median | conservative_status | selection_reason |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-06-28 | South Africa vs Canada | draw | B | 0.241093 | 0.151093 | primary | best_risk_adjusted_EV_median_for_fixture |
| 2026-06-29 | Brazil vs Japan | away | B | 0.533419 | 0.473419 | primary | best_risk_adjusted_EV_median_for_fixture |
| 2026-06-29 | Brazil vs Japan | draw | A | 0.410156 | 0.280156 | watchlist | secondary_watchlist_max_one_primary_per_fixture |
| 2026-06-29 | Germany vs Paraguay | draw | A | 0.757494 | 0.597494 | excluded | extreme_draw_edge_bad_historical_calibration |
| 2026-06-30 | France vs Sweden | draw | A | 0.434744 | 0.354744 | primary | best_risk_adjusted_EV_median_for_fixture |
| 2026-06-30 | Ivory Coast vs Norway | away | B | 0.524017 | 0.484017 | primary | best_risk_adjusted_EV_median_for_fixture |
| 2026-06-30 | Netherlands vs Morocco | away | A | 0.318894 | 0.268894 | primary | best_risk_adjusted_EV_median_for_fixture |
| 2026-06-30 | Netherlands vs Morocco | draw | A | 0.236964 | 0.136964 | watchlist | secondary_watchlist_max_one_primary_per_fixture |
| 2026-07-01 | Belgium vs Senegal | draw | A | 0.160076 | 0.080076 | primary | best_risk_adjusted_EV_median_for_fixture |
| 2026-07-01 | England vs DR Congo | draw | A | 0.429273 | 0.349273 | primary | best_risk_adjusted_EV_median_for_fixture |
| 2026-07-01 | Mexico vs Ecuador | home | A | 0.299476 | 0.269476 | primary | best_risk_adjusted_EV_median_for_fixture |
| 2026-07-02 | Portugal vs Croatia | draw | A | 0.24181 | 0.16181 | primary | best_risk_adjusted_EV_median_for_fixture |
| 2026-07-02 | Spain vs Austria | draw | A | 0.435226 | 0.325226 | primary | best_risk_adjusted_EV_median_for_fixture |
| 2026-07-02 | USA vs Bosnia & Herzegovina | draw | A | 0.291204 | 0.211204 | primary | best_risk_adjusted_EV_median_for_fixture |
| 2026-07-03 | Australia vs Egypt | home | A | 0.13517 | 0.08517 | primary | best_risk_adjusted_EV_median_for_fixture |
| 2026-07-03 | Australia vs Egypt | draw | A | 0.095992 | -0.004008 | watchlist | secondary_watchlist_max_one_primary_per_fixture |
| 2026-07-03 | Switzerland vs Algeria | draw | A | 0.283972 | 0.153972 | primary | best_risk_adjusted_EV_median_for_fixture |
| 2026-07-03 | Switzerland vs Algeria | away | B | 0.197323 | 0.137323 | watchlist | secondary_watchlist_max_one_primary_per_fixture |
| 2026-07-04 | Colombia vs Ghana | home | A | 0.161239 | 0.131239 | primary | best_risk_adjusted_EV_median_for_fixture |

## Interpretation

- Conservative primary selection allows at most one primary candidate per fixture.
- Secondary/watchlist rows remain useful for monitoring but are not primary signals.
- Multi-outcome exposure can indicate a broad market-favorite fade or an inconsistent signal.
- No betting automation is generated.
