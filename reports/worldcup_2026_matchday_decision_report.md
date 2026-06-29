# World Cup 2026 Matchday Decision Report

generated_at: `2026-06-29T00:27:34+00:00`

## Fixtures With Odds

| kickoff_utc | fixture | source_fixture_id | bookmakers |
| --- | --- | --- | --- |
| 2026-06-28T19:00:00+00:00 | South Africa vs Canada | def55b09ef3d6854e3c01e74b5c63415 | 56 |
| 2026-06-29T17:00:00+00:00 | Brazil vs Japan | 4f3d72fba877939d36a5315618184093 | 57 |
| 2026-06-29T20:30:00+00:00 | Germany vs Paraguay | 4930db8e83436874d09e59bd0e29c1a5 | 56 |
| 2026-06-30T01:00:00+00:00 | Netherlands vs Morocco | 5a34afe2de99513ba48360b983cfe80c | 56 |
| 2026-06-30T17:00:00+00:00 | Ivory Coast vs Norway | ce017bea1a26252278053ce759e2416b | 57 |
| 2026-06-30T21:00:00+00:00 | France vs Sweden | 0b5491529142c9bcc3f88bf45ccb0a7b | 56 |
| 2026-07-01T01:00:00+00:00 | Mexico vs Ecuador | f58c55a9da96af562c31b7c5cca40187 | 57 |
| 2026-07-01T16:00:00+00:00 | England vs DR Congo | 5ff7744314f224c18d1604ee9cc19263 | 55 |
| 2026-07-01T20:00:00+00:00 | Belgium vs Senegal | 658ac8cbf214ca3cc150109b4ddc1e74 | 55 |
| 2026-07-02T00:00:00+00:00 | USA vs Bosnia & Herzegovina | 9eeb4876001f5a52ce3c3641bd5f1f2f | 56 |
| 2026-07-02T19:00:00+00:00 | Spain vs Austria | a518ac20df8f5c732b881e213ae0c230 | 56 |
| 2026-07-02T23:00:00+00:00 | Portugal vs Croatia | 852b4baf0be4b9eef2a30596a8d39249 | 54 |
| 2026-07-03T03:00:00+00:00 | Switzerland vs Algeria | c17fe2e46190d7ab6af01504ff240e82 | 55 |
| 2026-07-03T18:00:00+00:00 | Australia vs Egypt | fb270a3dac2b682c861bd674a5ff4a04 | 55 |
| 2026-07-03T22:00:00+00:00 | Argentina vs Cape Verde | 3e161b2448ed76d6b0c0f5bda6fd5bf2 | 54 |
| 2026-07-04T01:30:00+00:00 | Colombia vs Ghana | 88e032a2b2e5042d26db3f0da1df924a | 55 |

## Requested Fixture Coverage

| fixture | in_odds |
| --- | --- |
| Brazil vs Japan | True |
| Germany vs Paraguay | True |
| Netherlands vs Morocco | True |

## Current v4.1 Draw-adjusted Candidates

| fixture | outcome | p_v4_1_adjusted | EV_v4_1_adjusted | baseline_status | final_today_status |
| --- | --- | --- | --- | --- | --- |
| Brazil vs Japan | away | 0.314938 | 0.763652 | primary_strict | paper_track_primary |
| Ivory Coast vs Norway | away | 0.813303 | 0.724202 | primary_strict | paper_track_primary |
| Mexico vs Ecuador | home | 0.629834 | 0.486408 | primary_strict | paper_track_primary |
| Netherlands vs Morocco | away | 0.3984 | 0.553761 | primary_strict | paper_track_primary |
| Australia vs Egypt | home | 0.375598 | 0.352152 | primary_strict | paper_track_watchlist |
| Colombia vs Ghana | home | 0.812102 | 0.339968 | primary_strict | paper_track_watchlist |
| Switzerland vs Algeria | away | 0.299601 | 0.378163 | watchlist | paper_track_watchlist |

## XGBoost Confirmation

| fixture | outcome | p_xgb | p_market_median | EV_xgb | agreement_status | final_today_status |
| --- | --- | --- | --- | --- | --- | --- |
| Brazil vs Japan | away | 0.311729 | 0.179127 | 0.776855 | confirmed_by_xgb | paper_track_primary |
| Ivory Coast vs Norway | away | 0.688884 | 0.475764 | 0.474212 | confirmed_by_xgb | paper_track_primary |
| Mexico vs Ecuador | home | 0.474864 | 0.427292 | 0.130177 | confirmed_by_xgb | paper_track_primary |
| Netherlands vs Morocco | away | 0.395093 | 0.258087 | 0.560617 | confirmed_by_xgb | paper_track_primary |
| Australia vs Egypt | home | 0.303067 | 0.286889 | 0.091043 | weakly_confirmed | paper_track_watchlist |
| Colombia vs Ghana | home | 0.629522 | 0.623664 | 0.038711 | weakly_confirmed | paper_track_watchlist |
| Switzerland vs Algeria | away | 0.297996 | 0.216906 | 0.40058 | confirmed_by_xgb | paper_track_watchlist |
| Belgium vs Senegal | away | 0.329786 | 0.255808 | 0.319144 | xgb_only | needs_manual_review |
| Colombia vs Ghana | draw | 0.274343 | 0.243147 | 0.11109 | xgb_only | needs_manual_review |
| Mexico vs Ecuador | draw | 0.352949 | 0.319819 | 0.111789 | xgb_only | needs_manual_review |
| Portugal vs Croatia | away | 0.236303 | 0.193306 | 0.252405 | xgb_only | needs_manual_review |

## Final Paper-tracking Table

| fixture | outcome | v4.1 adjusted prob | XGBoost prob | market median prob | odds_taken | EV v4.1 | EV XGB | status | reason |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Brazil vs Japan | away | 0.314938 | 0.311729 | 0.179127 | 5.7 | 0.763652 | 0.776855 | paper_track_primary | XGBoost clears EV/edge thresholds for existing primary_strict outcome. |
| Ivory Coast vs Norway | away | 0.813303 | 0.688884 | 0.475764 | 2.14 | 0.724202 | 0.474212 | paper_track_primary | XGBoost clears EV/edge thresholds for existing primary_strict outcome. |
| Mexico vs Ecuador | home | 0.629834 | 0.474864 | 0.427292 | 2.38 | 0.486408 | 0.130177 | paper_track_primary | XGBoost clears EV/edge thresholds for existing primary_strict outcome. |
| Netherlands vs Morocco | away | 0.3984 | 0.395093 | 0.258087 | 3.95 | 0.553761 | 0.560617 | paper_track_primary | XGBoost clears EV/edge thresholds for existing primary_strict outcome. |
| Australia vs Egypt | home | 0.375598 | 0.303067 | 0.286889 | 3.6 | 0.352152 | 0.091043 | paper_track_watchlist | XGBoost is above market but below one or more candidate thresholds. |
| Colombia vs Ghana | home | 0.812102 | 0.629522 | 0.623664 | 1.65 | 0.339968 | 0.038711 | paper_track_watchlist | XGBoost is above market but below one or more candidate thresholds. |
| Switzerland vs Algeria | away | 0.299601 | 0.297996 | 0.216906 | 4.7 | 0.378163 | 0.40058 | paper_track_watchlist | XGBoost clears EV/edge thresholds for existing watchlist outcome. |
| Belgium vs Senegal | away | 0.204964 | 0.329786 | 0.255808 | 4.0 | -0.180142 | 0.319144 | needs_manual_review | XGBoost positive-EV candidate not present in v4.1 stability matrix. |
| Colombia vs Ghana | draw | 0.212565 | 0.274343 | 0.243147 | 4.05 | -0.139111 | 0.11109 | needs_manual_review | XGBoost positive-EV candidate not present in v4.1 stability matrix. |
| Mexico vs Ecuador | draw | 0.327843 | 0.352949 | 0.319819 | 3.15 | 0.032706 | 0.111789 | needs_manual_review | XGBoost positive-EV candidate not present in v4.1 stability matrix. |
| Portugal vs Croatia | away | 0.195099 | 0.236303 | 0.193306 | 5.3 | 0.034025 | 0.252405 | needs_manual_review | XGBoost positive-EV candidate not present in v4.1 stability matrix. |

## Warnings

- diagnostic_only: `true`
- no real bets
- no betting automation
- no realized ROI
- no final CLV
- model risk: XGBoost is a shadow sanity check, not a production replacement
- promote_to_production: `false`
