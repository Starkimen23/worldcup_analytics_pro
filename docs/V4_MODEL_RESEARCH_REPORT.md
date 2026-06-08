# V4 Model Research Report

## Data nueva conseguida

- Se creo estructura v4 aislada bajo `data/external/v4`, `data/raw/v4` y
  `data/processed/v4`.
- Se genero un seed local de `international_matches_clean` desde historicos del
  Mundial si no hay fuente internacional completa configurada.
- Se descargaron resultados internacionales masculinos `martj42` y FIFA ranking
  historico `Dato-Futbol` cuando la red fue autorizada.
- Se generaron Elo dinamico, forma rolling, market forecast-only, contexto WC2026
  pending y feature store.

## Data no conseguida aun

- International results completos fuera de Mundiales: martj42 fue ingerido, pero
  requiere revision de licencia/frescura y monitoreo de actualizaciones.
- FIFA historico as-of: Dato-Futbol fue ingerido hasta su corte mantenido, pero
  falta validacion legal/oficial para produccion.
- FIFA historico as-of posterior a Sept 2024: falta fuente oficial/licenciada.
- API-Football: depende de API key/plan.
- Clima, altitud, viaje y descanso reales: faltan schedule/venue geocode y
  proveedor comercial de weather si el producto es pagado.

## Features construidas

- Dynamic Elo pre-match.
- Rolling form last 5/10/20.
- Opponent-adjusted form.
- Current market/squad forecast-only.
- Context schema para venue/rest/travel.
- Candidato entrenado `v4_trained_softmax_elo_form` con split temporal y
  calibracion por temperatura en validacion.

Feature store actual: 49339 partidos.

## Comparacion v4 vs v3.1, todos los partidos disponibles

| model | evaluated_matches | accuracy | balanced_accuracy | log_loss | brier_score | ranked_probability_score | ece | draw_f1 | leakage_safe_backtest | production_candidate | decision | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v4_ensemble_research | 49339 | 0.560591 | 0.479288 | 0.942846 | 0.557978 | 0.565989 | 0.024521 | 0.0 | True | False | research_only_not_promoted | International-results backtest; v3.1 static baseline is current-snapshot diagnostic and may skip teams outside its rating universe. |
| v4_poisson_dynamic_lambdas | 49339 | 0.566955 | 0.482373 | 0.946367 | 0.559582 | 0.575937 | 0.059786 | 0.0 | True | False | research_only_not_promoted | International-results backtest; v3.1 static baseline is current-snapshot diagnostic and may skip teams outside its rating universe. |
| v4_dynamic_elo_form_logistic | 49339 | 0.55749 | 0.477503 | 0.970943 | 0.570119 | 0.564313 | 0.061633 | 0.0 | True | False | research_only_not_promoted | International-results backtest; v3.1 static baseline is current-snapshot diagnostic and may skip teams outside its rating universe. |
| v3_1_static_current_baseline | 44605 | 0.506087 | 0.442701 | 1.037429 | 0.618157 | 0.62325 | 0.028226 | 0.00077 | False | False | research_only_not_promoted | International-results backtest; v3.1 static baseline is current-snapshot diagnostic and may skip teams outside its rating universe. |

## Comparacion common-subset contra v3.1

| model | scope | evaluated_matches | accuracy | balanced_accuracy | log_loss | brier_score | ranked_probability_score | ece | draw_f1 | leakage_safe_backtest | production_candidate | decision | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v4_ensemble_research | common_matches_with_v31_prediction | 44605 | 0.557673 | 0.480157 | 0.945125 | 0.560005 | 0.563765 | 0.026636 | 0.0 | True | False | research_only_not_promoted | Common subset where v3.1 could score the match; v3.1 remains current-snapshot/non-leakage-free. |
| v4_poisson_dynamic_lambdas | common_matches_with_v31_prediction | 44605 | 0.564219 | 0.483423 | 0.947765 | 0.560691 | 0.573084 | 0.056574 | 0.0 | True | False | research_only_not_promoted | Common subset where v3.1 could score the match; v3.1 remains current-snapshot/non-leakage-free. |
| v4_dynamic_elo_form_logistic | common_matches_with_v31_prediction | 44605 | 0.554377 | 0.478178 | 0.972644 | 0.57254 | 0.562431 | 0.064285 | 0.0 | True | False | research_only_not_promoted | Common subset where v3.1 could score the match; v3.1 remains current-snapshot/non-leakage-free. |
| v3_1_static_current_baseline | common_matches_with_v31_prediction | 44605 | 0.506087 | 0.442701 | 1.037429 | 0.618157 | 0.62325 | 0.028226 | 0.00077 | False | False | research_only_not_promoted | Common subset where v3.1 could score the match; v3.1 remains current-snapshot/non-leakage-free. |

## Candidato entrenado temporal

| model | split | temperature | evaluated_matches | accuracy | balanced_accuracy | log_loss | brier_score | ranked_probability_score | ece | draw_f1 | leakage_safe_backtest | production_candidate | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v4_trained_softmax_elo_form | train | 1.0 | 33588 | 0.577379 | 0.466885 | 0.915409 | 0.539662 | 0.532216 | 0.010304 | 0.0 | True | False | research_only_not_promoted |
| v4_trained_softmax_elo_form | validation | 1.0 | 7709 | 0.581917 | 0.480712 | 0.903618 | 0.532281 | 0.506378 | 0.016806 | 0.0 | True | False | research_only_not_promoted |
| v4_trained_softmax_elo_form | test | 1.0 | 8042 | 0.599851 | 0.496153 | 0.874737 | 0.514553 | 0.489773 | 0.024275 | 0.0 | True | False | research_only_not_promoted |

## Decision

Mejor candidato entrenado temporal: `v4_trained_softmax_elo_form` en test con log_loss=0.874737 y brier_score=0.514553. No se promueve todavia porque faltan revision legal/comercial de fuentes, validacion externa por torneos/eras, calibracion de empates y features live/as-of de disponibilidad, market temporal, sede, descanso y clima.

## Riesgos

- Los resultados internacionales abiertos mejoran mucho la cobertura, pero
  todavia requieren revision de fuente/licencia antes de produccion.
- v3.1 baseline historico usa snapshot actual y por tanto no es leakage-free.
- v4 no debe promoverse hasta tener FIFA/matches/market/weather as-of.
