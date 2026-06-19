# P1A — comparación del modelo de goles

El candidato es una regresión Poisson independiente entrenada sobre features estrictamente prepartido. Poisson v3.1 se incluye como referencia operativa, pero sus ratings son un snapshot actual: su fila histórica no es leakage-safe y no constituye un benchmark ex ante limpio.

| Modelo | Split | Scope | N | Goal log-lik./match | RMSE goles | MAE goles | Log loss 1X2 | Brier 1X2 | O2.5 Brier |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| goal_model_p1a | validation | all_rows | 7709 | -2.9147 | 1.3303 | 0.9713 | 0.9049 | 0.5336 | 0.2419 |
| goal_model_p1a | test | all_rows | 8124 | -2.8915 | 1.2954 | 0.9768 | 0.8776 | 0.5157 | 0.2490 |
| goal_model_p1a | validation | common_with_v31 | 6848 | -2.8282 | 1.2149 | 0.9278 | 0.9059 | 0.5348 | 0.2442 |
| poisson_v3_1_current_snapshot | validation | common_with_v31 | 6848 | -3.0511 | 1.3414 | 0.9976 | 1.0113 | 0.6007 | 0.2514 |
| goal_model_p1a | test | common_with_v31 | 7304 | -2.8411 | 1.2517 | 0.9526 | 0.8780 | 0.5173 | 0.2501 |
| poisson_v3_1_current_snapshot | test | common_with_v31 | 7304 | -3.0471 | 1.3670 | 1.0028 | 0.9749 | 0.5769 | 0.2518 |

## Decisión

`offline_candidate_only_not_default`.

Poisson v3.1 uses current snapshot ratings and is not a leakage-safe historical baseline; integration also requires the v4.2 1X2 gate, which did not pass.

No se implementó Dixon–Coles en P1A: el baseline mínimo entrenado ya permite medir el salto frente a lambdas heurísticos sin añadir otra capa antes de validar el modelo independiente.
