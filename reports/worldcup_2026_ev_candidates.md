# World Cup 2026 EV / Disagreement Candidates

This is a research and paper-tracking report. Rows are candidates and model-vs-market disagreements, not realized edge.

## Summary

| metric | value |
| --- | --- |
| odds_rows | 890 |
| odds_rows_scoped_total | 970 |
| odds_fixtures | 16 |
| prediction_rows | 16 |
| predictable_fixtures | 16 |
| bookmakers | 57 |
| joined_opportunities | 48 |
| candidate_count | 19 |
| paper_tracking_candidates | 19 |
| price_mode | best |
| source | The Odds API |
| requests_remaining | 496 |
| has_results | False |
| diagnostic_only | True |

## Filters

| metric | value |
| --- | --- |
| ev_threshold | 0.03 |
| edge_threshold | 0.02 |
| min_odds | 1.4 |
| max_odds | 8.0 |
| min_bookmakers | 3 |
| min_feature_quality | 0.7 |

## Fixtures

| match_date | kickoff_utc | home_team | away_team | research_fixture_id | source_fixture_id | num_bookmakers | feature_quality_score | diagnostic_only |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-06-28 | 2026-06-28T19:00:00+00:00 | South Africa | Canada | wc2026_odds_b43923f9eb1bb566 | def55b09ef3d6854e3c01e74b5c63415 | 56 | 1.0 | True |
| 2026-06-29 | 2026-06-29T20:30:00+00:00 | Germany | Paraguay | wc2026_odds_a672ba1c2f9be9fa | 4930db8e83436874d09e59bd0e29c1a5 | 56 | 1.0 | True |
| 2026-06-29 | 2026-06-29T17:00:00+00:00 | Brazil | Japan | wc2026_odds_e0d348b296c51f9d | 4f3d72fba877939d36a5315618184093 | 57 | 1.0 | True |
| 2026-06-30 | 2026-06-30T17:00:00+00:00 | Ivory Coast | Norway | wc2026_odds_531cfc8274c71f83 | ce017bea1a26252278053ce759e2416b | 57 | 0.9 | True |
| 2026-06-30 | 2026-06-30T01:00:00+00:00 | Netherlands | Morocco | wc2026_odds_de9760e8ee7d735c | 5a34afe2de99513ba48360b983cfe80c | 56 | 1.0 | True |
| 2026-06-30 | 2026-06-30T21:00:00+00:00 | France | Sweden | wc2026_odds_edceed3981056cfa | 0b5491529142c9bcc3f88bf45ccb0a7b | 56 | 1.0 | True |
| 2026-07-01 | 2026-07-01T01:00:00+00:00 | Mexico | Ecuador | wc2026_odds_2b10587c41ed3d57 | f58c55a9da96af562c31b7c5cca40187 | 57 | 1.0 | True |
| 2026-07-01 | 2026-07-01T20:00:00+00:00 | Belgium | Senegal | wc2026_odds_a4d4de1aa1d2c63c | 658ac8cbf214ca3cc150109b4ddc1e74 | 55 | 1.0 | True |
| 2026-07-01 | 2026-07-01T16:00:00+00:00 | England | DR Congo | wc2026_odds_f0d899079d359633 | 5ff7744314f224c18d1604ee9cc19263 | 55 | 1.0 | True |
| 2026-07-02 | 2026-07-02T23:00:00+00:00 | Portugal | Croatia | wc2026_odds_63b1128823bf9058 | 852b4baf0be4b9eef2a30596a8d39249 | 54 | 1.0 | True |
| 2026-07-02 | 2026-07-02T00:00:00+00:00 | USA | Bosnia & Herzegovina | wc2026_odds_b115a2ee48142946 | 9eeb4876001f5a52ce3c3641bd5f1f2f | 56 | 1.0 | True |
| 2026-07-02 | 2026-07-02T19:00:00+00:00 | Spain | Austria | wc2026_odds_c464a0b91b524fd2 | a518ac20df8f5c732b881e213ae0c230 | 56 | 1.0 | True |
| 2026-07-03 | 2026-07-03T22:00:00+00:00 | Argentina | Cape Verde | wc2026_odds_042fe24c7314caf7 | 3e161b2448ed76d6b0c0f5bda6fd5bf2 | 54 | 1.0 | True |
| 2026-07-03 | 2026-07-03T18:00:00+00:00 | Australia | Egypt | wc2026_odds_80d3a6cea78a7b31 | fb270a3dac2b682c861bd674a5ff4a04 | 55 | 1.0 | True |
| 2026-07-03 | 2026-07-03T03:00:00+00:00 | Switzerland | Algeria | wc2026_odds_c14cd7191a3f6f9e | c17fe2e46190d7ab6af01504ff240e82 | 55 | 1.0 | True |
| 2026-07-04 | 2026-07-04T01:30:00+00:00 | Colombia | Ghana | wc2026_odds_3431fe2a24db8241 | 88e032a2b2e5042d26db3f0da1df924a | 55 | 1.0 | True |

## Candidates

| match_date | home_team | away_team | outcome | bookmaker | price_mode | odds_type | num_bookmakers | odds_taken | model_prob | market_prob_novig | edge_prob | ev | source_quality_score | feature_quality_score | candidate_filter_reason |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-06-28 | South Africa | Canada | draw | market_best | best | nan | 56 | 3.8 | 0.346819 | 0.270721 | 0.076098 | 0.317912 | 0.6 | 1.0 | candidate;future_fixture_no_result |
| 2026-06-29 | Germany | Paraguay | draw | market_best | best | nan | 56 | 5.7 | 0.304199 | 0.177743 | 0.126456 | 0.733935 | 0.6 | 1.0 | candidate;future_fixture_no_result |
| 2026-06-29 | Brazil | Japan | away | market_best | best | nan | 57 | 5.6 | 0.272038 | 0.17764 | 0.094398 | 0.52341 | 0.6 | 1.0 | candidate;future_fixture_no_result |
| 2026-06-29 | Brazil | Japan | draw | market_best | best | nan | 57 | 3.95 | 0.353621 | 0.252174 | 0.101447 | 0.396804 | 0.6 | 1.0 | candidate;future_fixture_no_result |
| 2026-06-30 | Ivory Coast | Norway | away | market_best | best | nan | 57 | 2.12 | 0.730482 | 0.473657 | 0.256826 | 0.548622 | 0.6 | 0.9 | candidate;future_fixture_no_result |
| 2026-06-30 | Netherlands | Morocco | away | market_best | best | nan | 56 | 3.9 | 0.343341 | 0.25715 | 0.08619 | 0.339028 | 0.6 | 1.0 | candidate;future_fixture_no_result |
| 2026-06-30 | Netherlands | Morocco | draw | market_best | best | nan | 56 | 3.31 | 0.364361 | 0.302987 | 0.061374 | 0.206035 | 0.6 | 1.0 | candidate;future_fixture_no_result |
| 2026-06-30 | France | Sweden | draw | market_best | best | nan | 56 | 6.5 | 0.218279 | 0.1552 | 0.063079 | 0.418811 | 0.6 | 1.0 | candidate;future_fixture_no_result |
| 2026-07-01 | Mexico | Ecuador | home | market_best | best | nan | 57 | 2.36 | 0.556923 | 0.426135 | 0.130788 | 0.314339 | 0.6 | 1.0 | candidate;future_fixture_no_result |
| 2026-07-01 | Belgium | Senegal | draw | market_best | best | nan | 55 | 3.36 | 0.343954 | 0.298662 | 0.045292 | 0.155685 | 0.6 | 1.0 | candidate;future_fixture_no_result |
| 2026-07-01 | England | DR Congo | draw | market_best | best | nan | 55 | 6.0 | 0.231651 | 0.169538 | 0.062113 | 0.389903 | 0.6 | 1.0 | candidate;future_fixture_no_result |
| 2026-07-02 | Portugal | Croatia | draw | market_best | best | nan | 54 | 3.65 | 0.335202 | 0.274872 | 0.060329 | 0.223485 | 0.6 | 1.0 | candidate;future_fixture_no_result |
| 2026-07-02 | USA | Bosnia & Herzegovina | draw | market_best | best | nan | 56 | 5.3 | 0.239743 | 0.190028 | 0.049715 | 0.270637 | 0.6 | 1.0 | candidate;future_fixture_no_result |
| 2026-07-02 | Spain | Austria | draw | market_best | best | nan | 56 | 5.7 | 0.252338 | 0.176093 | 0.076245 | 0.438327 | 0.6 | 1.0 | candidate;future_fixture_no_result |
| 2026-07-03 | Australia | Egypt | draw | market_best | best | nan | 55 | 3.06 | 0.359339 | 0.331352 | 0.027987 | 0.099576 | 0.6 | 1.0 | candidate;future_fixture_no_result |
| 2026-07-03 | Australia | Egypt | home | market_best | best | nan | 55 | 3.6 | 0.325341 | 0.281649 | 0.043691 | 0.171226 | 0.6 | 1.0 | candidate;future_fixture_no_result |
| 2026-07-03 | Switzerland | Algeria | away | market_best | best | nan | 55 | 4.6 | 0.259778 | 0.218731 | 0.041048 | 0.194981 | 0.6 | 1.0 | candidate;future_fixture_no_result |
| 2026-07-03 | Switzerland | Algeria | draw | market_best | best | nan | 55 | 3.65 | 0.354397 | 0.275661 | 0.078737 | 0.29355 | 0.6 | 1.0 | candidate;future_fixture_no_result |
| 2026-07-04 | Colombia | Ghana | home | market_best | best | nan | 55 | 1.65 | 0.730471 | 0.617686 | 0.112785 | 0.205277 | 0.6 | 1.0 | candidate;future_fixture_no_result |

## Warnings

- No realized ROI yet for future/current fixtures.
- No final CLV yet; current snapshots need later closing-line comparison.
- Odds snapshots are current only and can move before kickoff.
- Candidates require paper tracking before any performance interpretation.
- diagnostic_only=true for future/current fixtures without settled results.
