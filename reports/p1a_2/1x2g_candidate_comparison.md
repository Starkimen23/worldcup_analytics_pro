# P1A.2 — candidato 1X2G

Goal model seleccionado en validation: `poisson_calibrated_v3`. Peso v4.1 seleccionado exclusivamente en validation: `0.4`.

| Variante | Split | N | Accuracy | Balanced | Log Loss | Brier | RPS | ECE | Draw F1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| production_v4_1_poisson_v31 | validation | 7709 | 0.5671 | 0.5073 | 0.9183 | 0.5395 | 0.5019 | 0.0283 | 0.2621 |
| v4_1_best_goal_p1a_2 | validation | 7709 | 0.5671 | 0.5073 | 0.9183 | 0.5395 | 0.5019 | 0.0283 | 0.2621 |
| blended_1x2_best_goal_p1a_2 | validation | 7709 | 0.5841 | 0.4866 | 0.9025 | 0.5318 | 0.5038 | 0.0248 | 0.0379 |
| goal_model_only | validation | 7709 | 0.5772 | 0.4686 | 0.9072 | 0.5351 | 0.5079 | 0.0124 | 0.0000 |
| production_v4_1_poisson_v31 | test | 8124 | 0.5905 | 0.5202 | 0.8806 | 0.5169 | 0.4845 | 0.0196 | 0.2271 |
| v4_1_best_goal_p1a_2 | test | 8124 | 0.5905 | 0.5202 | 0.8806 | 0.5169 | 0.4845 | 0.0196 | 0.2271 |
| blended_1x2_best_goal_p1a_2 | test | 8124 | 0.6011 | 0.5004 | 0.8715 | 0.5124 | 0.4887 | 0.0199 | 0.0196 |
| goal_model_only | test | 8124 | 0.5958 | 0.4882 | 0.8797 | 0.5173 | 0.4941 | 0.0130 | 0.0021 |

## Goles frente a Poisson v3.1

| Split | N común | Candidate Goal LL | v3.1 Goal LL | Candidate RMSE | v3.1 RMSE |
|---|---:|---:|---:|---:|---:|
| test | 7304 | -2.8331 | -3.0471 | 1.2398 | 1.3670 |
| validation | 6848 | -2.8290 | -3.0511 | 1.2182 | 1.3414 |

Decisión: **SHADOW_ONLY**. El default no cambia.
