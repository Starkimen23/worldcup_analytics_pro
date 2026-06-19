# P1A.3 — comparación de calibradores de empate

Familia seleccionada solo en validation: `blend_with_draw_constraint` con `{'v4_1_weight': 0.95}`. Dentro del conjunto factible se maximiza Draw F1; Log Loss, Brier y ECE resuelven empates. Test sólo se usa después para promotion gates.

## Ganador por familia en validation

| Familia | Parámetros | Factible | Draw F1 | Log Loss | Brier | ECE |
|---|---|---|---:|---:|---:|---:|
| draw_bias_calibration | `{'bias': 0.2}` | sí | 0.2367 | 0.9119 | 0.5380 | 0.0455 |
| class_temperature_calibration | `{'draw_temperature': 0.6}` | no | 0.0553 | 0.9007 | 0.5309 | 0.0188 |
| draw_mass_floor | `{'edge_floor': 0.18, 'elo_threshold': 75.0, 'max_floor': 0.24}` | no | 0.0379 | 0.9083 | 0.5343 | 0.0329 |
| scoreline_draw_boost | `{'draw_boost': 2.0}` | no | 0.3551 | 0.9300 | 0.5509 | 0.0607 |
| dixon_coles_rho | `{'rho': -0.2}` | no | 0.1813 | 0.9077 | 0.5349 | 0.0287 |
| blend_with_draw_constraint | `{'v4_1_weight': 0.95}` | sí | 0.2537 | 0.9155 | 0.5383 | 0.0261 |

El CSV `draw_calibration_grid.csv` conserva todos los puntos del grid, no sólo estos representantes.

## Métricas validation/test

| Variante | Split | Log Loss | Brier | RPS | ECE | Accuracy | Balanced | Draw precision | Draw recall | Draw F1 | P(draw) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| v4_1 | validation | 0.9183 | 0.5395 | 0.5019 | 0.0283 | 0.5671 | 0.5073 | 0.3057 | 0.2294 | 0.2621 | 0.3040 |
| goal_model_only | validation | 0.9072 | 0.5351 | 0.5079 | 0.0124 | 0.5772 | 0.4686 | 0.0000 | 0.0000 | 0.0000 | 0.2326 |
| p1a_2_blend | validation | 0.9025 | 0.5318 | 0.5038 | 0.0248 | 0.5841 | 0.4866 | 0.3600 | 0.0200 | 0.0379 | 0.2611 |
| v4_1_1x2_goal_scorelines | validation | 0.9183 | 0.5395 | 0.5019 | 0.0283 | 0.5671 | 0.5073 | 0.3057 | 0.2294 | 0.2621 | 0.3040 |
| draw_bias_calibration | validation | 0.9119 | 0.5380 | 0.5000 | 0.0455 | 0.5675 | 0.4927 | 0.2936 | 0.1983 | 0.2367 | 0.3004 |
| class_temperature_calibration | validation | 0.9007 | 0.5309 | 0.5048 | 0.0188 | 0.5840 | 0.4878 | 0.3506 | 0.0300 | 0.0553 | 0.2499 |
| draw_mass_floor | validation | 0.9083 | 0.5343 | 0.5042 | 0.0329 | 0.5841 | 0.4866 | 0.3600 | 0.0200 | 0.0379 | 0.2695 |
| scoreline_draw_boost | validation | 0.9300 | 0.5509 | 0.4971 | 0.0607 | 0.5451 | 0.5037 | 0.3003 | 0.4344 | 0.3551 | 0.3450 |
| dixon_coles_rho | validation | 0.9077 | 0.5349 | 0.4989 | 0.0287 | 0.5736 | 0.4896 | 0.2967 | 0.1306 | 0.1813 | 0.2871 |
| blend_with_draw_constraint | validation | 0.9155 | 0.5383 | 0.5019 | 0.0261 | 0.5695 | 0.5070 | 0.3082 | 0.2156 | 0.2537 | 0.3004 |
| v4_1 | test | 0.8806 | 0.5169 | 0.4845 | 0.0196 | 0.5905 | 0.5202 | 0.3044 | 0.1811 | 0.2271 | 0.2889 |
| goal_model_only | test | 0.8797 | 0.5173 | 0.4941 | 0.0130 | 0.5958 | 0.4882 | 0.6667 | 0.0011 | 0.0021 | 0.2211 |
| p1a_2_blend | test | 0.8715 | 0.5124 | 0.4887 | 0.0199 | 0.6011 | 0.5004 | 0.3065 | 0.0101 | 0.0196 | 0.2482 |
| v4_1_1x2_goal_scorelines | test | 0.8806 | 0.5169 | 0.4845 | 0.0196 | 0.5905 | 0.5202 | 0.3044 | 0.1811 | 0.2271 | 0.2889 |
| draw_bias_calibration | test | 0.8787 | 0.5172 | 0.4852 | 0.0425 | 0.5910 | 0.5076 | 0.3003 | 0.1438 | 0.1945 | 0.2861 |
| class_temperature_calibration | test | 0.8703 | 0.5118 | 0.4900 | 0.0106 | 0.6014 | 0.5020 | 0.3571 | 0.0186 | 0.0354 | 0.2335 |
| draw_mass_floor | test | 0.8777 | 0.5153 | 0.4891 | 0.0308 | 0.6011 | 0.5004 | 0.3065 | 0.0101 | 0.0196 | 0.2593 |
| scoreline_draw_boost | test | 0.8941 | 0.5283 | 0.4824 | 0.0578 | 0.5698 | 0.5171 | 0.2992 | 0.3586 | 0.3262 | 0.3293 |
| dixon_coles_rho | test | 0.8747 | 0.5145 | 0.4840 | 0.0256 | 0.5956 | 0.5047 | 0.2991 | 0.0868 | 0.1346 | 0.2728 |
| blend_with_draw_constraint | test | 0.8785 | 0.5160 | 0.4846 | 0.0216 | 0.5901 | 0.5162 | 0.2962 | 0.1588 | 0.2067 | 0.2855 |

## Métricas del goal model

Las calibraciones 1X2 no reentrenan lambdas ni scorelines; por eso Goal LL y RMSE son invariantes entre variantes.

| Split | Goal LL / partido | Goal RMSE |
|---|---:|---:|
| validation | -2.9241 | 1.3485 |
| test | -2.8832 | 1.2840 |

Recomendación arquitectónica: **v4_1_for_1x2_plus_poisson_calibrated_v3_for_scorelines**.
