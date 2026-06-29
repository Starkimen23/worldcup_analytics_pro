# P1B.1 XGBoost Calibration and Blend Audit

generated_at: `2026-06-29T00:48:29+00:00`

## Decision

| metric | value |
| --- | --- |
| selected_calibrator | xgb_isotonic_ovr |
| selected_alpha_v4_1_weight | 0.1 |
| xgb_calibrated_approved | False |
| blend_approved | True |
| blend_draw_f1_regression | True |
| promote_to_shadow | True |
| promote_to_production | False |
| reason | Blend improves validation log loss/ECE, does not worsen test log loss/draw gap, and preserves current candidates, but draw F1 regresses; use as probabilistic shadow only. |

## Approval Targets

| target | value |
| --- | --- |
| test_log_loss_max | 0.88095 |
| test_ece_max | 0.02 |
| test_abs_draw_gap_max | 0.058 |
| test_draw_f1_min | 0.226667 |

## Key Metrics

| model | family | split | alpha | log_loss | ece | draw_f1 | draw_calibration_gap | accuracy | balanced_accuracy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| xgb_isotonic_ovr | xgb_calibration | validation |  | 0.896924 | 0.009284 | 0.00111 | -0.000298 | 0.58529 | 0.487425 |
| xgb_isotonic_ovr | xgb_calibration | test |  | 0.873839 | 0.015142 | 0.0 | -0.009546 | 0.601104 | 0.500529 |
| v4_1_weighted_softmax_elo_form | baseline | validation | 1.0 | 0.918258 | 0.028276 | 0.262139 | 0.070492 | 0.567129 | 0.50734 |
| v4_1_weighted_softmax_elo_form | baseline | test | 1.0 | 0.88095 | 0.019664 | 0.226667 | 0.057899 | 0.591048 | 0.520411 |
| v4_1_blend_xgb_calibrated_selected | selected_blend | validation | 0.1 | 0.896014 | 0.007018 | 0.002217 | 0.006781 | 0.584901 | 0.487791 |
| v4_1_blend_xgb_calibrated_selected | selected_blend | test | 0.1 | 0.868891 | 0.01448 | 0.0 | -0.002801 | 0.600245 | 0.500592 |

## Blend Validation Grid

| alpha | log_loss | ece | draw_f1 | abs_draw_calibration_gap |
| --- | --- | --- | --- | --- |
| 0.0 | 0.896924 | 0.009284 | 0.00111 | 0.000298 |
| 0.05 | 0.896158 | 0.008346 | 0.00111 | 0.003242 |
| 0.1 | 0.896014 | 0.007018 | 0.002217 | 0.006781 |
| 0.15 | 0.896073 | 0.008362 | 0.002216 | 0.010321 |
| 0.2 | 0.89629 | 0.007745 | 0.005519 | 0.01386 |
| 0.25 | 0.89665 | 0.009208 | 0.006601 | 0.0174 |
| 0.3 | 0.897145 | 0.01087 | 0.009847 | 0.020939 |
| 0.35 | 0.897771 | 0.012111 | 0.017279 | 0.024479 |
| 0.4 | 0.898525 | 0.013377 | 0.035941 | 0.028018 |
| 0.45 | 0.899406 | 0.01556 | 0.062087 | 0.031558 |
| 0.5 | 0.900415 | 0.014963 | 0.080897 | 0.035097 |
| 0.55 | 0.901551 | 0.016405 | 0.098239 | 0.038637 |
| 0.6 | 0.902818 | 0.019455 | 0.124174 | 0.042176 |
| 0.65 | 0.904217 | 0.019369 | 0.159499 | 0.045716 |
| 0.7 | 0.905752 | 0.019725 | 0.1842 | 0.049255 |
| 0.75 | 0.907428 | 0.022584 | 0.19436 | 0.052795 |
| 0.8 | 0.909252 | 0.023993 | 0.211531 | 0.056334 |
| 0.85 | 0.911232 | 0.026643 | 0.225501 | 0.059874 |
| 0.9 | 0.91338 | 0.023334 | 0.241624 | 0.063413 |
| 0.95 | 0.915713 | 0.026403 | 0.253338 | 0.066953 |
| 1.0 | 0.918258 | 0.028276 | 0.262139 | 0.070492 |

## Candidate Preservation

| fixture | outcome | baseline_status | p_market_median | p_blend_selected | EV_blend_selected | candidate_preserved |
| --- | --- | --- | --- | --- | --- | --- |
| Brazil vs Japan | away | primary_strict | 0.179127 | 0.27388 | 0.561117 | True |
| Ivory Coast vs Norway | away | primary_strict | 0.475764 | 0.720324 | 0.541493 | True |
| Netherlands vs Morocco | away | primary_strict | 0.258087 | 0.356518 | 0.408244 | True |
| Mexico vs Ecuador | home | primary_strict | 0.427292 | 0.61304 | 0.459036 | True |
| Australia vs Egypt | home | primary_strict | 0.286889 | 0.416424 | 0.499126 | True |
| Switzerland vs Algeria | away | watchlist | 0.216906 | 0.262935 | 0.235795 | True |
| Colombia vs Ghana | home | primary_strict | 0.623664 | 0.725609 | 0.197255 | True |

## Guardrails

- calibration fit split: `validation`
- blend alpha selected by validation log loss
- test split used only for audit
- diagnostic_only: `true`
- promote_to_production: `false`
- betting automation: `false`
