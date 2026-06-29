# World Cup 2026 v4.1 vs XGBoost Candidates

generated_at: `2026-06-29T00:27:29+00:00`

## Summary

| metric | value |
| --- | --- |
| rows | 11 |
| agreement_status_counts | {'confirmed_by_xgb': 5, 'xgb_only': 4, 'weakly_confirmed': 2} |
| final_today_status_counts | {'paper_track_primary': 4, 'needs_manual_review': 4, 'paper_track_watchlist': 3} |
| diagnostic_only | True |
| betting_automation | False |
| production_touched | False |

## Current v4.1 Candidates

| fixture | outcome | p_v4_1_adjusted | p_xgb | p_market_median | EV_v4_1_adjusted | EV_xgb | agreement_status | final_today_status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Brazil vs Japan | away | 0.314938 | 0.311729 | 0.179127 | 0.763652 | 0.776855 | confirmed_by_xgb | paper_track_primary |
| Ivory Coast vs Norway | away | 0.813303 | 0.688884 | 0.475764 | 0.724202 | 0.474212 | confirmed_by_xgb | paper_track_primary |
| Mexico vs Ecuador | home | 0.629834 | 0.474864 | 0.427292 | 0.486408 | 0.130177 | confirmed_by_xgb | paper_track_primary |
| Netherlands vs Morocco | away | 0.3984 | 0.395093 | 0.258087 | 0.553761 | 0.560617 | confirmed_by_xgb | paper_track_primary |
| Australia vs Egypt | home | 0.375598 | 0.303067 | 0.286889 | 0.352152 | 0.091043 | weakly_confirmed | paper_track_watchlist |
| Colombia vs Ghana | home | 0.812102 | 0.629522 | 0.623664 | 0.339968 | 0.038711 | weakly_confirmed | paper_track_watchlist |
| Switzerland vs Algeria | away | 0.299601 | 0.297996 | 0.216906 | 0.378163 | 0.40058 | confirmed_by_xgb | paper_track_watchlist |

## XGBoost-only Candidates

| fixture | outcome | p_v4_1_adjusted | p_xgb | p_market_median | EV_v4_1_adjusted | EV_xgb | agreement_status | final_today_status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Belgium vs Senegal | away | 0.204964 | 0.329786 | 0.255808 | -0.180142 | 0.319144 | xgb_only | needs_manual_review |
| Colombia vs Ghana | draw | 0.212565 | 0.274343 | 0.243147 | -0.139111 | 0.11109 | xgb_only | needs_manual_review |
| Mexico vs Ecuador | draw | 0.327843 | 0.352949 | 0.319819 | 0.032706 | 0.111789 | xgb_only | needs_manual_review |
| Portugal vs Croatia | away | 0.195099 | 0.236303 | 0.193306 | 0.034025 | 0.252405 | xgb_only | needs_manual_review |

## Warnings

- diagnostic_only: `true`
- no real bets
- no betting automation
- no realized ROI
- no production promotion
