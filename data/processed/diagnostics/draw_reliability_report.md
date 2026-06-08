# Draw Reliability Report

## Global draw calibration

Baseline weighted absolute draw reliability gap: 0.027935.

The current model concentrates draw probabilities in a narrow band. Reliability is reasonable in probability space, but argmax classification never selects draw because home/away probabilities usually remain higher.

## Candidate viewed beside baseline

Selected candidate for reliability comparison: `fold_draw_isotonic_layer`.

| candidate | folds | draw_precision | draw_recall | draw_f1 | predicted_draw_rate | actual_draw_rate | accuracy | brier_score | brier_delta_vs_baseline | log_loss | log_loss_delta_vs_baseline | ece | ece_delta_vs_baseline | heavy_favorite_brier | heavy_favorite_brier_delta_vs_baseline | balanced_brier | strong_favorite_predicted_draw_rate | wc2010_2022_brier | wc2010_2022_brier_delta_vs_baseline | too_many_draws | degrades_strong_favorites | passes_robust_gate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| poisson_current | 16 | 0 | 0 | 0 | 0 | 0.230469 | 0.572266 | 0.556321 | 0 | 0.941468 | 0 | 0.110511 | 0 | 0.439928 | 0 | 0.663789 | 0 | 0.565196 | 0 | False | False | False |
| phase_draw_prior | 16 | 0 | 0 | 0 | 0 | 0.230469 | 0.572266 | 0.556323 | 0.000002 | 0.941466 | -0.000002 | 0.110562 | 0.000051 | 0.439899 | -0.000029 | 0.663805 | 0 | 0.565199 | 0.000003 | False | False | False |
| dynamic_draw_prior_by_rating_gap | 16 | 0 | 0 | 0 | 0 | 0.230469 | 0.572266 | 0.556332 | 0.000011 | 0.941484 | 0.000016 | 0.110535 | 0.000024 | 0.439901 | -0.000027 | 0.663787 | 0 | 0.565212 | 0.000016 | False | False | False |
| balanced_draw_inflation | 16 | 0 | 0 | 0 | 0 | 0.230469 | 0.572266 | 0.556629 | 0.000308 | 0.942009 | 0.000542 | 0.108076 | -0.002435 | 0.439932 | 0.000004 | 0.664732 | 0 | 0.565644 | 0.000448 | False | False | False |
| bivariate_low_score_correction | 16 | 0 | 0 | 0 | 0 | 0.230469 | 0.572266 | 0.556782 | 0.000461 | 0.942176 | 0.000709 | 0.110015 | -0.000496 | 0.440204 | 0.000276 | 0.663961 | 0 | 0.565866 | 0.00067 | False | False | False |
| fold_draw_isotonic_layer | 16 | 0.369792 | 0.080738 | 0.131148 | 0.041992 | 0.230469 | 0.575195 | 0.556924 | 0.000603 | 0.960768 | 0.0193 | 0.099494 | -0.011017 | 0.43913 | -0.000798 | 0.665692 | 0 | 0.570272 | 0.005076 | False | False | False |
| dixon_coles_low_score | 16 | 0 | 0 | 0 | 0 | 0.230469 | 0.572266 | 0.557012 | 0.000691 | 0.942555 | 0.001088 | 0.10963 | -0.000881 | 0.44026 | 0.000331 | 0.664162 | 0 | 0.5662 | 0.001004 | False | False | False |
