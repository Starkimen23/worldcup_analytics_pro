# P1A.2 — comparación de candidatos de goles

Todos los modelos usan train `<2010`, calibración exclusivamente en validation `2010–2017` y evaluación final en test `>=2018`. No se utilizó data externa ni market snapshots.

| Modelo | Split | N | Goal LL | Scoreline LL | RMSE | MAE | 1X2 LL | Brier | ECE | Totals cal. | Top-3 | λ min/max |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| poisson_independent_v1 | validation | 7709 | -2.9147 | 2.9599 | 1.3315 | 0.9709 | 0.9049 | 0.5336 | 0.0143 | 0.0500 | 0.3618 | 0.11/7.39 |
| poisson_independent_v1 | test | 8124 | -2.8915 | 2.9280 | 1.2924 | 0.9753 | 0.8776 | 0.5157 | 0.0159 | 0.0766 | 0.3591 | 0.12/7.39 |
| poisson_regularized_v2 | validation | 7709 | -2.9296 | 2.9661 | 1.3500 | 0.9750 | 0.9069 | 0.5347 | 0.0142 | 0.0531 | 0.3626 | 0.20/4.00 |
| poisson_regularized_v2 | test | 8124 | -2.8956 | 2.9299 | 1.2913 | 0.9742 | 0.8798 | 0.5170 | 0.0143 | 0.0778 | 0.3580 | 0.20/4.00 |
| poisson_calibrated_v3 | validation | 7709 | -2.9241 | 2.9591 | 1.3485 | 0.9610 | 0.9072 | 0.5351 | 0.0124 | 0.0180 | 0.3639 | 0.20/4.00 |
| poisson_calibrated_v3 | test | 8124 | -2.8832 | 2.9149 | 1.2840 | 0.9573 | 0.8797 | 0.5173 | 0.0130 | 0.0450 | 0.3618 | 0.20/4.00 |
| dixon_coles_v1 | validation | 7709 | -2.9241 | 2.9592 | 1.3476 | 0.9630 | 0.9059 | 0.5342 | 0.0136 | 0.0234 | 0.3624 | 0.20/4.00 |
| dixon_coles_v1 | test | 8124 | -2.8832 | 2.9168 | 1.2841 | 0.9597 | 0.8779 | 0.5161 | 0.0151 | 0.0476 | 0.3608 | 0.20/4.00 |

## Selección

Mejor variante elegida solo con validation: `poisson_calibrated_v3`.

`poisson_regularized_v2` aplica L2 más fuerte, shrinkage 8% a la media global y clipping λ=[0.20, 4.00]. `poisson_calibrated_v3` añade scale/draw/low-score elegidos en validation. `dixon_coles_v1` implementa la corrección clásica de cuatro celdas de baja anotación con rho validado.

Ninguna variante se promueve desde este script; la decisión corresponde al gate 1X2G.
