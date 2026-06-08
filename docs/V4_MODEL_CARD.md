# V4 Model Card

## Model status

Research candidate only. Not promoted to production.

## Intended use

Evaluate whether as-of international form and dynamic Elo can improve WC2026
forecasting over v3.1 once complete data is acquired.

## Candidates

- `v4_dynamic_elo_form_logistic`
- `v4_poisson_dynamic_lambdas`
- `v4_ensemble_research`
- `v4_trained_softmax_elo_form`
- `v3_1_static_current_baseline` diagnostic baseline

## Evaluation summary, all available matches

| model | evaluated_matches | accuracy | balanced_accuracy | log_loss | brier_score | ranked_probability_score | ece | draw_f1 | leakage_safe_backtest | production_candidate | decision | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v4_ensemble_research | 49339 | 0.560591 | 0.479288 | 0.942846 | 0.557978 | 0.565989 | 0.024521 | 0.0 | True | False | research_only_not_promoted | International-results backtest; v3.1 static baseline is current-snapshot diagnostic and may skip teams outside its rating universe. |
| v4_poisson_dynamic_lambdas | 49339 | 0.566955 | 0.482373 | 0.946367 | 0.559582 | 0.575937 | 0.059786 | 0.0 | True | False | research_only_not_promoted | International-results backtest; v3.1 static baseline is current-snapshot diagnostic and may skip teams outside its rating universe. |
| v4_dynamic_elo_form_logistic | 49339 | 0.55749 | 0.477503 | 0.970943 | 0.570119 | 0.564313 | 0.061633 | 0.0 | True | False | research_only_not_promoted | International-results backtest; v3.1 static baseline is current-snapshot diagnostic and may skip teams outside its rating universe. |
| v3_1_static_current_baseline | 44605 | 0.506087 | 0.442701 | 1.037429 | 0.618157 | 0.62325 | 0.028226 | 0.00077 | False | False | research_only_not_promoted | International-results backtest; v3.1 static baseline is current-snapshot diagnostic and may skip teams outside its rating universe. |

## Evaluation summary, common subset with v3.1

| model | scope | evaluated_matches | accuracy | balanced_accuracy | log_loss | brier_score | ranked_probability_score | ece | draw_f1 | leakage_safe_backtest | production_candidate | decision | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v4_ensemble_research | common_matches_with_v31_prediction | 44605 | 0.557673 | 0.480157 | 0.945125 | 0.560005 | 0.563765 | 0.026636 | 0.0 | True | False | research_only_not_promoted | Common subset where v3.1 could score the match; v3.1 remains current-snapshot/non-leakage-free. |
| v4_poisson_dynamic_lambdas | common_matches_with_v31_prediction | 44605 | 0.564219 | 0.483423 | 0.947765 | 0.560691 | 0.573084 | 0.056574 | 0.0 | True | False | research_only_not_promoted | Common subset where v3.1 could score the match; v3.1 remains current-snapshot/non-leakage-free. |
| v4_dynamic_elo_form_logistic | common_matches_with_v31_prediction | 44605 | 0.554377 | 0.478178 | 0.972644 | 0.57254 | 0.562431 | 0.064285 | 0.0 | True | False | research_only_not_promoted | Common subset where v3.1 could score the match; v3.1 remains current-snapshot/non-leakage-free. |
| v3_1_static_current_baseline | common_matches_with_v31_prediction | 44605 | 0.506087 | 0.442701 | 1.037429 | 0.618157 | 0.62325 | 0.028226 | 0.00077 | False | False | research_only_not_promoted | Common subset where v3.1 could score the match; v3.1 remains current-snapshot/non-leakage-free. |

## Trained temporal candidate

| model | split | temperature | evaluated_matches | accuracy | balanced_accuracy | log_loss | brier_score | ranked_probability_score | ece | draw_f1 | leakage_safe_backtest | production_candidate | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v4_trained_softmax_elo_form | train | 1.0 | 33588 | 0.577379 | 0.466885 | 0.915409 | 0.539662 | 0.532216 | 0.010304 | 0.0 | True | False | research_only_not_promoted |
| v4_trained_softmax_elo_form | validation | 1.0 | 7709 | 0.581917 | 0.480712 | 0.903618 | 0.532281 | 0.506378 | 0.016806 | 0.0 | True | False | research_only_not_promoted |
| v4_trained_softmax_elo_form | test | 1.0 | 8042 | 0.599851 | 0.496153 | 0.874737 | 0.514553 | 0.489773 | 0.024275 | 0.0 | True | False | research_only_not_promoted |

## Production gate

Mejor candidato entrenado temporal: `v4_trained_softmax_elo_form` en test con log_loss=0.874737 y brier_score=0.514553. No se promueve todavia porque faltan revision legal/comercial de fuentes, validacion externa por torneos/eras, calibracion de empates y features live/as-of de disponibilidad, market temporal, sede, descanso y clima.

## Ethical/commercial governance

No illegal scraping, no ToS bypassing, no betting claims, no secrets exposure,
and no replacement of v3.1 until robust leakage-free metrics improve.
