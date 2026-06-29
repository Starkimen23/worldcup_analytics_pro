# World Cup 2026 CLV Snapshot Tracking

This is CLV-so-far tracking for paper candidates. It is not final CLV and does not imply realized edge.

## Summary

| metric | value |
| --- | --- |
| tracking_rows | 19 |
| status_counts | {'unchanged': 19} |
| previous_snapshot | R:\worldcup_analytics_pro\data\processed\odds\snapshots\odds_snapshot_20260628T225511Z.csv |
| positive_so_far | 0 |
| negative_so_far | 0 |
| diagnostic_only | True |

## Candidate Movement

| match_date | home_team | away_team | outcome | odds_taken | odds_previous | odds_current | clv_so_far_decimal | clv_status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-06-28 | South Africa | Canada | draw | 3.8 | 3.8 | 3.8 | 0.0 | unchanged |
| 2026-06-29 | Germany | Paraguay | draw | 5.7 | 5.7 | 5.7 | 0.0 | unchanged |
| 2026-06-29 | Brazil | Japan | away | 5.6 | 5.6 | 5.6 | 0.0 | unchanged |
| 2026-06-29 | Brazil | Japan | draw | 3.95 | 3.95 | 3.95 | 0.0 | unchanged |
| 2026-06-30 | Ivory Coast | Norway | away | 2.12 | 2.12 | 2.12 | 0.0 | unchanged |
| 2026-06-30 | Netherlands | Morocco | away | 3.9 | 3.9 | 3.9 | 0.0 | unchanged |
| 2026-06-30 | Netherlands | Morocco | draw | 3.31 | 3.31 | 3.31 | 0.0 | unchanged |
| 2026-06-30 | France | Sweden | draw | 6.5 | 6.5 | 6.5 | 0.0 | unchanged |
| 2026-07-01 | Mexico | Ecuador | home | 2.36 | 2.36 | 2.36 | 0.0 | unchanged |
| 2026-07-01 | Belgium | Senegal | draw | 3.36 | 3.36 | 3.36 | 0.0 | unchanged |
| 2026-07-01 | England | DR Congo | draw | 6.0 | 6.0 | 6.0 | 0.0 | unchanged |
| 2026-07-02 | Portugal | Croatia | draw | 3.65 | 3.65 | 3.65 | 0.0 | unchanged |
| 2026-07-02 | USA | Bosnia & Herzegovina | draw | 5.3 | 5.3 | 5.3 | 0.0 | unchanged |
| 2026-07-02 | Spain | Austria | draw | 5.7 | 5.7 | 5.7 | 0.0 | unchanged |
| 2026-07-03 | Australia | Egypt | draw | 3.06 | 3.06 | 3.06 | 0.0 | unchanged |
| 2026-07-03 | Australia | Egypt | home | 3.6 | 3.6 | 3.6 | 0.0 | unchanged |
| 2026-07-03 | Switzerland | Algeria | away | 4.6 | 4.6 | 4.6 | 0.0 | unchanged |
| 2026-07-03 | Switzerland | Algeria | draw | 3.65 | 3.65 | 3.65 | 0.0 | unchanged |
| 2026-07-04 | Colombia | Ghana | home | 1.65 | 1.65 | 1.65 | 0.0 | unchanged |

## Interpretation

- `clv_so_far_decimal = odds_taken / odds_current - 1`.
- Positive CLV so far means the available price moved down after the tracked price.
- Negative CLV so far means the available price moved up after the tracked price.
- Final CLV requires a closing snapshot near kickoff.
- ROI/profit requires settled results and is not calculated here.
