# P2F vs Poisson v3.1 Consistency Audit

## Decision

| item | status |
| --- | --- |
| P2F served 1X2 decision | production |
| v4.1 probabilities | probabilistic benchmark source |
| Poisson v3.1 | scoreline auxiliary production |
| P2F in tournament simulation | disabled |
| lambda_scale/Dixon-Coles candidate | research_only |
| production_change_recommended | False |

## Summary

| scope | rows | p2f_draws | top_score_draws | poisson_bucket_draws | draw_decision_top_non_draw | non_draw_decision_poisson_draw | material_issue_rate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| current | 16 | 2 | 10 | 0 | 1 | 0 | 0.0625 |
| historical_overlap | 251 | 56 | 134 | 0 | 8 | 0 | 0.031873 |

## Current Fixture Issues

| match_date | home_team | away_team | p2f_decision | most_likely_score | top_scoreline_result | poisson_bucket_decision | consistency_issue | ui_note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-06-28 | South Africa | Canada | away_win | 1-1 | draw | home_win | p2f_non_draw_top_score_draw | Separacion esperada: la decision 1X2 favorece ganador; el marcador individual mas probable es empate. |
| 2026-06-29 | Brazil | Japan | draw | 1-0 | home_win | home_win | p2f_draw_top_score_non_draw | Partido cerrado: la decision ajustada 1X2 favorece empate, aunque el marcador individual mas probable del auxiliar Poisson no es empate. |
| 2026-06-30 | Ivory Coast | Norway | away_win | 1-1 | draw | home_win | p2f_non_draw_top_score_draw | Separacion esperada: la decision 1X2 favorece ganador; el marcador individual mas probable es empate. |
| 2026-06-30 | Netherlands | Morocco | draw | 1-1 | draw | home_win | p2f_draw_poisson_bucket_non_draw | Separacion esperada: P2F recomienda empate; la distribucion agregada de goles inclina home/away. |
| 2026-07-01 | Belgium | Senegal | home_win | 1-1 | draw | home_win | p2f_non_draw_top_score_draw | Separacion esperada: la decision 1X2 favorece ganador; el marcador individual mas probable es empate. |
| 2026-07-01 | Mexico | Ecuador | home_win | 1-1 | draw | away_win | p2f_non_draw_top_score_draw | Separacion esperada: la decision 1X2 favorece ganador; el marcador individual mas probable es empate. |
| 2026-07-02 | Portugal | Croatia | home_win | 1-1 | draw | home_win | p2f_non_draw_top_score_draw | Separacion esperada: la decision 1X2 favorece ganador; el marcador individual mas probable es empate. |
| 2026-07-02 | USA | Bosnia & Herzegovina | home_win | 1-1 | draw | home_win | p2f_non_draw_top_score_draw | Separacion esperada: la decision 1X2 favorece ganador; el marcador individual mas probable es empate. |
| 2026-07-03 | Australia | Egypt | home_win | 1-1 | draw | home_win | p2f_non_draw_top_score_draw | Separacion esperada: la decision 1X2 favorece ganador; el marcador individual mas probable es empate. |
| 2026-07-03 | Switzerland | Algeria | home_win | 1-1 | draw | home_win | p2f_non_draw_top_score_draw | Separacion esperada: la decision 1X2 favorece ganador; el marcador individual mas probable es empate. |
| 2026-07-04 | Colombia | Ghana | home_win | 1-1 | draw | home_win | p2f_non_draw_top_score_draw | Separacion esperada: la decision 1X2 favorece ganador; el marcador individual mas probable es empate. |

## Historical Overlap Examples

| match_date | home_team | away_team | actual_result | p2f_decision | most_likely_score | top_scoreline_result | poisson_bucket_decision | consistency_issue |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2010-06-11 | Uruguay | France | draw | away_win | 1-1 | draw | away_win | p2f_non_draw_top_score_draw |
| 2010-06-11 | South Africa | Mexico | draw | away_win | 1-1 | draw | away_win | p2f_non_draw_top_score_draw |
| 2010-06-13 | Algeria | Slovenia | away_win | draw | 1-1 | draw | home_win | p2f_draw_poisson_bucket_non_draw |
| 2010-06-13 | Serbia | Ghana | away_win | home_win | 1-1 | draw | home_win | p2f_non_draw_top_score_draw |
| 2010-06-14 | Netherlands | Denmark | home_win | home_win | 1-1 | draw | home_win | p2f_non_draw_top_score_draw |
| 2010-06-14 | Japan | Cameroon | home_win | draw | 1-0 | home_win | home_win | p2f_draw_top_score_non_draw |
| 2010-06-15 | Ivory Coast | Portugal | draw | away_win | 1-1 | draw | away_win | p2f_non_draw_top_score_draw |
| 2010-06-15 | New Zealand | Slovakia | draw | draw | 0-1 | away_win | away_win | p2f_draw_top_score_non_draw |
| 2010-06-16 | South Africa | Uruguay | away_win | draw | 0-1 | away_win | away_win | p2f_draw_top_score_non_draw |
| 2010-06-16 | Spain | Switzerland | away_win | home_win | 1-1 | draw | home_win | p2f_non_draw_top_score_draw |
| 2010-06-17 | France | Mexico | away_win | draw | 2-0 | home_win | home_win | p2f_draw_top_score_non_draw |
| 2010-06-19 | Netherlands | Japan | home_win | home_win | 1-1 | draw | home_win | p2f_non_draw_top_score_draw |
| 2010-06-19 | Cameroon | Denmark | away_win | draw | 1-1 | draw | away_win | p2f_draw_poisson_bucket_non_draw |
| 2010-06-19 | Ghana | Australia | draw | draw | 1-1 | draw | away_win | p2f_draw_poisson_bucket_non_draw |
| 2010-06-20 | Slovakia | Paraguay | away_win | away_win | 1-1 | draw | away_win | p2f_non_draw_top_score_draw |
| 2010-06-20 | Brazil | Ivory Coast | home_win | home_win | 1-1 | draw | home_win | p2f_non_draw_top_score_draw |
| 2010-06-21 | Chile | Switzerland | home_win | home_win | 1-1 | draw | away_win | p2f_non_draw_top_score_draw |
| 2010-06-22 | Mexico | Uruguay | away_win | home_win | 1-1 | draw | away_win | p2f_non_draw_top_score_draw |
| 2010-06-22 | Nigeria | South Korea | draw | draw | 1-1 | draw | home_win | p2f_draw_poisson_bucket_non_draw |
| 2010-06-23 | Australia | Serbia | home_win | draw | 1-1 | draw | home_win | p2f_draw_poisson_bucket_non_draw |
| 2010-06-23 | United States | Algeria | home_win | home_win | 1-1 | draw | home_win | p2f_non_draw_top_score_draw |
| 2010-06-24 | Denmark | Japan | away_win | draw | 1-1 | draw | home_win | p2f_draw_poisson_bucket_non_draw |
| 2010-06-25 | Portugal | Brazil | draw | away_win | 1-1 | draw | away_win | p2f_non_draw_top_score_draw |
| 2010-06-26 | United States | Ghana | away_win | home_win | 1-1 | draw | home_win | p2f_non_draw_top_score_draw |
| 2010-06-26 | Uruguay | South Korea | home_win | home_win | 1-1 | draw | home_win | p2f_non_draw_top_score_draw |
| 2010-06-27 | Germany | England | home_win | draw | 1-1 | draw | away_win | p2f_draw_poisson_bucket_non_draw |
| 2010-06-29 | Spain | Portugal | home_win | home_win | 1-1 | draw | home_win | p2f_non_draw_top_score_draw |
| 2010-06-29 | Paraguay | Japan | draw | draw | 1-1 | draw | away_win | p2f_draw_poisson_bucket_non_draw |
| 2010-07-02 | Netherlands | Brazil | home_win | draw | 1-1 | draw | away_win | p2f_draw_poisson_bucket_non_draw |
| 2010-07-03 | Argentina | Germany | away_win | draw | 1-1 | draw | home_win | p2f_draw_poisson_bucket_non_draw |

## Interpretation

- This report is explanatory only; it does not alter probabilities, scorelines, simulations or odds benchmarks.
- A non-draw top scoreline with a P2F draw decision is not automatically wrong because 1X2 classes aggregate many scorelines.
- UI should name the layers separately: served 1X2 decision, v4.1 probabilities, and Poisson auxiliary scorelines.
