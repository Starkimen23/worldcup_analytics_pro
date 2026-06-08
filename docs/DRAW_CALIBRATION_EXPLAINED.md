# Calibracion de empates

Generado: 2026-06-06 15:52:01 UTC

## Hallazgo principal

El modelo puede asignar probabilidad material de empate, pero el argmax 1X2 rara
vez o nunca elige empate porque las probabilidades de victoria suman muchos
scorelines. En varios matchups, 1-1 puede ser el scoreline individual mas
probable sin que "empate" sea la clase 1X2 mas alta.

## Evidencia por gap de rating

| rating_gap_bin | n_matches | actual_draw_rate | avg_predicted_draw_probability | avg_lambda_total | avg_lambda_abs_diff | avg_rating_gap | argmax_draw_rate | brier_score | log_loss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0-3 | 34 | 0.264706 | 0.257065 | 2.699897 | 0.175903 | 1.459412 | 0.0 | 0.627581 | 1.043618 |
| 3-6 | 41 | 0.365854 | 0.254846 | 2.709932 | 0.254629 | 4.336098 | 0.0 | 0.669371 | 1.103828 |
| 6-10 | 62 | 0.225806 | 0.252169 | 2.720882 | 0.328695 | 7.874516 | 0.0 | 0.628075 | 1.044295 |
| 10-15 | 76 | 0.197368 | 0.24365 | 2.746504 | 0.540493 | 12.339605 | 0.0 | 0.588037 | 0.988071 |
| 15-24 | 101 | 0.316832 | 0.230082 | 2.77128 | 0.825385 | 19.300792 | 0.0 | 0.58524 | 0.979957 |
| 24-40 | 101 | 0.178218 | 0.198252 | 2.848709 | 1.261285 | 30.853663 | 0.0 | 0.457194 | 0.801622 |
| 40+ | 33 | 0.121212 | 0.170652 | 2.923697 | 1.5916 | 51.242121 | 0.0 | 0.359153 | 0.653728 |

## Candidatos auditados

| candidate | folds | draw_precision | draw_recall | draw_f1 | predicted_draw_rate | actual_draw_rate | accuracy | brier_score | brier_delta_vs_baseline | log_loss | log_loss_delta_vs_baseline | ece | ece_delta_vs_baseline | heavy_favorite_brier | heavy_favorite_brier_delta_vs_baseline | balanced_brier | strong_favorite_predicted_draw_rate | wc2010_2022_brier | wc2010_2022_brier_delta_vs_baseline | too_many_draws | degrades_strong_favorites | passes_robust_gate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| poisson_current | 16 | 0.0 | 0.0 | 0.0 | 0.0 | 0.230469 | 0.572266 | 0.556321 | 0.0 | 0.941468 | 0.0 | 0.110511 | 0.0 | 0.439928 | 0.0 | 0.663789 | 0.0 | 0.565196 | 0.0 | False | False | False |
| phase_draw_prior | 16 | 0.0 | 0.0 | 0.0 | 0.0 | 0.230469 | 0.572266 | 0.556323 | 2e-06 | 0.941466 | -2e-06 | 0.110562 | 5.1e-05 | 0.439899 | -2.9e-05 | 0.663805 | 0.0 | 0.565199 | 3e-06 | False | False | False |
| dynamic_draw_prior_by_rating_gap | 16 | 0.0 | 0.0 | 0.0 | 0.0 | 0.230469 | 0.572266 | 0.556332 | 1.1e-05 | 0.941484 | 1.6e-05 | 0.110535 | 2.4e-05 | 0.439901 | -2.7e-05 | 0.663787 | 0.0 | 0.565212 | 1.6e-05 | False | False | False |
| balanced_draw_inflation | 16 | 0.0 | 0.0 | 0.0 | 0.0 | 0.230469 | 0.572266 | 0.556629 | 0.000308 | 0.942009 | 0.000542 | 0.108076 | -0.002435 | 0.439932 | 4e-06 | 0.664732 | 0.0 | 0.565644 | 0.000448 | False | False | False |
| bivariate_low_score_correction | 16 | 0.0 | 0.0 | 0.0 | 0.0 | 0.230469 | 0.572266 | 0.556782 | 0.000461 | 0.942176 | 0.000709 | 0.110015 | -0.000496 | 0.440204 | 0.000276 | 0.663961 | 0.0 | 0.565866 | 0.00067 | False | False | False |
| fold_draw_isotonic_layer | 16 | 0.369792 | 0.080738 | 0.131148 | 0.041992 | 0.230469 | 0.575195 | 0.556924 | 0.000603 | 0.960768 | 0.0193 | 0.099494 | -0.011017 | 0.43913 | -0.000798 | 0.665692 | 0.0 | 0.570272 | 0.005076 | False | False | False |
| dixon_coles_low_score | 16 | 0.0 | 0.0 | 0.0 | 0.0 | 0.230469 | 0.572266 | 0.557012 | 0.000691 | 0.942555 | 0.001088 | 0.10963 | -0.000881 | 0.44026 | 0.000331 | 0.664162 | 0.0 | 0.5662 | 0.001004 | False | False | False |

Los reportes existentes indican que capas isotonic/draw y ajustes low-score no
pasaron gates robustos para promocionarse. Por eso no se aplica recalibracion de
draw en produccion.

## Como comunicar empates en frontend

Bandas sugeridas de comunicacion, sin cambiar modelo:

- Menor a 0.18: empate bajo.
- 0.18 a 0.22: empate posible.
- 0.22 a 0.27: empate relevante.
- 0.27 o mas: empate muy relevante.

Estas bandas son redaccion/UX, no recalibracion. Deben acompanarse con
scorelines top y disclaimer.
