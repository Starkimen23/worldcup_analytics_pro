# P2B v4.1 Dirichlet Calibration Audit

generated_at: `2026-06-29T01:18:17+00:00`

## Decision

| metric | value |
| --- | --- |
| selected_l2 | 0.0 |
| p2b_dirichlet_approved | False |
| promote_to_production | False |
| reason | Dirichlet calibration is not approved; failed checks: test_draw_f1_ok. |

## Approval Targets

| target | value |
| --- | --- |
| test_abs_draw_gap_max | 0.02 |
| test_draw_f1_min | 0.28 |
| test_ece_max | 0.019 |
| test_log_loss_not_worse_than_v4_1 | True |

## Key Metrics

| model | split | l2 | accuracy | balanced_accuracy | macro_f1 | draw_f1 | draw_precision | draw_recall | predicted_draw_rate | actual_draw_rate | log_loss | ece | draw_calibration_gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v4_1_weighted_softmax_elo_form | validation |  | 0.567129 | 0.50734 | 0.504496 | 0.262139 | 0.305699 | 0.229444 | 0.17525 | 0.233493 | 0.918258 | 0.028276 | 0.070492 |
| p2b_v4_1_dirichlet_calibration | validation | 0.0 | 0.582047 | 0.485014 | 0.425133 | 0.0 | 0.0 | 0.0 | 0.0 | 0.233493 | 0.89933 | 0.007904 | -3e-06 |
| v4_1_weighted_softmax_elo_form | test |  | 0.591048 | 0.520411 | 0.512078 | 0.226667 | 0.304387 | 0.180563 | 0.136971 | 0.230901 | 0.88095 | 0.019664 | 0.057899 |
| p2b_v4_1_dirichlet_calibration | test | 0.0 | 0.601349 | 0.500258 | 0.440022 | 0.0 | 0.0 | 0.0 | 0.0 | 0.230901 | 0.869694 | 0.008479 | -0.007691 |

## Validation L2 Grid

| l2 | log_loss | ece | draw_f1 | predicted_draw_rate | draw_calibration_gap |
| --- | --- | --- | --- | --- | --- |
| 0.0 | 0.89933 | 0.007904 | 0.0 | 0.0 | -3e-06 |
| 0.001 | 0.899536 | 0.007559 | 0.0 | 0.0 | -0.000354 |
| 0.01 | 0.900316 | 0.010072 | 0.0 | 0.0 | -0.000111 |
| 0.05 | 0.9011 | 0.012051 | 0.00332 | 0.000908 | 0.003641 |
| 0.1 | 0.901952 | 0.011766 | 0.018418 | 0.005967 | 0.007608 |
| 0.25 | 0.903895 | 0.012267 | 0.056008 | 0.021274 | 0.016313 |
| 0.5 | 0.905915 | 0.009042 | 0.104186 | 0.045401 | 0.025837 |
| 1.0 | 0.908402 | 0.007705 | 0.158968 | 0.07822 | 0.037081 |
| 2.5 | 0.912045 | 0.013416 | 0.21107 | 0.118044 | 0.051226 |
| 5.0 | 0.914412 | 0.016641 | 0.234197 | 0.142042 | 0.059141 |
| 10.0 | 0.916076 | 0.021348 | 0.248093 | 0.157608 | 0.06425 |

## Current Fixtures Dirichlet Decisions

| fixture | p_draw_v4_1_raw | p_draw_dirichlet | argmax_decision_raw | argmax_decision_dirichlet | decision_changed |
| --- | --- | --- | --- | --- | --- |
| South Africa vs Canada | 0.3468189974775242 | 0.251090016559788 | away_win | away_win | False |
| Brazil vs Japan | 0.3536211782742003 | 0.2938461736686183 | home_win | home_win | False |
| Germany vs Paraguay | 0.3041991657982662 | 0.24591407882150781 | home_win | home_win | False |
| Ivory Coast vs Norway | 0.2238689156172563 | 0.15135866720278596 | away_win | away_win | False |
| France vs Sweden | 0.2182786113835858 | 0.17358278752908143 | home_win | home_win | False |
| Netherlands vs Morocco | 0.3643611759333057 | 0.29896022214800616 | draw | home_win | True |
| Belgium vs Senegal | 0.3439539934494536 | 0.2805208287232911 | home_win | home_win | False |
| England vs DR Congo | 0.2316505136704864 | 0.18680799689064959 | home_win | home_win | False |
| Mexico vs Ecuador | 0.3278430416869833 | 0.24393590368583506 | home_win | home_win | False |
| Portugal vs Croatia | 0.3352015011723706 | 0.2758043154219311 | home_win | home_win | False |
| Spain vs Austria | 0.2523381099125388 | 0.2079105208967424 | home_win | home_win | False |
| USA vs Bosnia & Herzegovina | 0.2397428055439169 | 0.17600798448769145 | home_win | home_win | False |
| Argentina vs Cape Verde | 0.1432300069070748 | 0.11005022703276042 | home_win | home_win | False |
| Australia vs Egypt | 0.3593385749333083 | 0.2978782886831684 | draw | home_win | True |
| Switzerland vs Algeria | 0.3543971585683994 | 0.29269541178005276 | home_win | home_win | False |
| Colombia vs Ghana | 0.2125651104482044 | 0.17113594867709522 | home_win | home_win | False |

## Interpretation

- Dirichlet calibration changes probabilities on the full 1X2 simplex.
- Approval requires draw gap, Draw F1, ECE, and log loss to clear the targets together.
- If calibration improves log loss/ECE by suppressing draw decisions, it is not enough.

## Guardrails

- diagnostic_only: `true`
- fit split: `validation`
- test split used only for audit
- /predict/match changed: `false`
- betting automation: `false`
