# Market Edge Backtest v4.1

## Resumen ejecutivo

Conclusión: **muestra insuficiente**.

- Modelo: `v4_1_weighted_softmax_elo_form`
- Split: `test`
- Fuente de mercado: `pinnacle_closing`
- Método no-vig: `shin`
- diagnostic_only: `True`
- leakage_checks_passed: `True`

Este reporte es offline/research. No automatiza apuestas, no usa dinero real y no cambia `/predict/match`.

## Cobertura

| metric | value |
| --- | --- |
| prediction_matches | 8174 |
| odds_rows_selected | 0 |
| joined_matches | 0 |
| joined_opportunities | 0 |
| matches_without_selected_odds | 8174 |

## Métricas globales de value

| metric | value |
| --- | --- |
| number_of_opportunities | 0 |
| number_of_bets | 0 |
| hit_rate |  |
| average_edge_prob |  |
| average_ev |  |
| average_ev_bets |  |
| total_staked |  |
| total_profit |  |
| roi |  |
| yield |  |
| max_drawdown |  |

## CLV

| metric | value |
| --- | --- |
| average_clv_decimal |  |
| average_clv_log |  |
| percent_positive_clv |  |
| closing_line_value_t_stat |  |

Si `diagnostic_only=true`, CLV puede ser `NA` porque la misma línea de cierre fue usada como odds_taken.

## Métricas predictivas

| metric | value |
| --- | --- |
| number_of_matches | 8174 |
| log_loss | 0.880896 |
| brier_score | 0.51684 |
| ranked_probability_score | 0.170623 |
| ece | 0.01998 |

Log Loss/Brier/ECE miden calidad probabilística; no prueban edge económico por sí solos.

## Segmentos

_No segment rows._

## Advertencias de leakage

- no_selected_odds

## Figuras

- No se generaron figuras porque no había datos suficientes o Plotly no estaba disponible.

## Próximos pasos

- P2B: calibración por segmento.
- P2C: challenger XGBoost/LightGBM.
- P2D: modelo Dixon-Coles.
- P2E: KAN goal model.
- P2F: stacking final.
- P2G: paper trading dashboard.
