# P2G v4.1 Dirichlet Draw Floor Audit

generated_at: `2026-06-29T01:36:17+00:00`

## Decision

| metric | value |
| --- | --- |
| selected_draw_floor | 0.1 |
| p2g_draw_floor_approved | False |
| promote_to_production | False |
| reason | Dirichlet draw floor is not approved; failed checks: test_draw_f1_ok. |

## Success Targets

| target | value |
| --- | --- |
| test_ece_max | 0.015 |
| test_draw_f1_min | 0.2 |
| test_abs_draw_gap_max | 0.02 |

## Key Rows

| split | draw_floor | accuracy | macro_f1 | draw_f1 | draw_precision | draw_recall | predicted_draw_rate | actual_draw_rate | log_loss | ece | draw_calibration_gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| validation | 0.0 | 0.582047 | 0.425133 | 0.0 | 0.0 | 0.0 | 0.0 | 0.233493 | 0.89933 | 0.007904 | -3e-06 |
| validation | 0.1 | 0.582047 | 0.425133 | 0.0 | 0.0 | 0.0 | 0.0 | 0.233493 | 0.901032 | 0.006948 | 0.00247 |
| test | 0.0 | 0.601349 | 0.440022 | 0.0 | 0.0 | 0.0 | 0.0 | 0.230901 | 0.869694 | 0.008479 | -0.007691 |
| test | 0.1 | 0.601349 | 0.440022 | 0.0 | 0.0 | 0.0 | 0.0 | 0.230901 | 0.87128 | 0.011423 | -0.004352 |

## Full Sweep

| split | draw_floor | accuracy | macro_f1 | draw_f1 | draw_precision | draw_recall | predicted_draw_rate | actual_draw_rate | log_loss | ece | draw_calibration_gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| test | 0.0 | 0.601349 | 0.440022 | 0.0 | 0.0 | 0.0 | 0.0 | 0.230901 | 0.869694 | 0.008479 | -0.007691 |
| test | 0.1 | 0.601349 | 0.440022 | 0.0 | 0.0 | 0.0 | 0.0 | 0.230901 | 0.87128 | 0.011423 | -0.004352 |
| test | 0.12 | 0.601349 | 0.440022 | 0.0 | 0.0 | 0.0 | 0.0 | 0.230901 | 0.871932 | 0.013321 | -0.002396 |
| test | 0.15 | 0.601349 | 0.440022 | 0.0 | 0.0 | 0.0 | 0.0 | 0.230901 | 0.873253 | 0.01719 | 0.001632 |
| test | 0.18 | 0.601349 | 0.440022 | 0.0 | 0.0 | 0.0 | 0.0 | 0.230901 | 0.875256 | 0.022377 | 0.007114 |
| test | 0.2 | 0.601349 | 0.440022 | 0.0 | 0.0 | 0.0 | 0.0 | 0.230901 | 0.876939 | 0.026714 | 0.011627 |
| test | 0.22 | 0.601349 | 0.440022 | 0.0 | 0.0 | 0.0 | 0.0 | 0.230901 | 0.878908 | 0.030816 | 0.016924 |
| test | 0.25 | 0.601349 | 0.440022 | 0.0 | 0.0 | 0.0 | 0.0 | 0.230901 | 0.882222 | 0.038339 | 0.026603 |
| validation | 0.0 | 0.582047 | 0.425133 | 0.0 | 0.0 | 0.0 | 0.0 | 0.233493 | 0.89933 | 0.007904 | -3e-06 |
| validation | 0.1 | 0.582047 | 0.425133 | 0.0 | 0.0 | 0.0 | 0.0 | 0.233493 | 0.901032 | 0.006948 | 0.00247 |
| validation | 0.12 | 0.582047 | 0.425133 | 0.0 | 0.0 | 0.0 | 0.0 | 0.233493 | 0.901813 | 0.008385 | 0.00395 |
| validation | 0.15 | 0.582047 | 0.425133 | 0.0 | 0.0 | 0.0 | 0.0 | 0.233493 | 0.903038 | 0.011333 | 0.00702 |
| validation | 0.18 | 0.582047 | 0.425133 | 0.0 | 0.0 | 0.0 | 0.0 | 0.233493 | 0.904524 | 0.015464 | 0.011391 |
| validation | 0.2 | 0.582047 | 0.425133 | 0.0 | 0.0 | 0.0 | 0.0 | 0.233493 | 0.905853 | 0.018917 | 0.015098 |
| validation | 0.22 | 0.582047 | 0.425133 | 0.0 | 0.0 | 0.0 | 0.0 | 0.233493 | 0.90737 | 0.023029 | 0.019584 |
| validation | 0.25 | 0.582047 | 0.425133 | 0.0 | 0.0 | 0.0 | 0.0 | 0.233493 | 0.910043 | 0.030822 | 0.028077 |

## Current Fixtures

| fixture | p_draw_floor | argmax_decision_floor |
| --- | --- | --- |
| South Africa vs Canada | 0.2510900165597881 | away_win |
| Brazil vs Japan | 0.2938461736686183 | home_win |
| Germany vs Paraguay | 0.24591407882150781 | home_win |
| Ivory Coast vs Norway | 0.15135866720278596 | away_win |
| France vs Sweden | 0.17358278752908143 | home_win |
| Netherlands vs Morocco | 0.29896022214800616 | home_win |
| Belgium vs Senegal | 0.2805208287232911 | home_win |
| England vs DR Congo | 0.18680799689064959 | home_win |
| Mexico vs Ecuador | 0.24393590368583506 | home_win |
| Portugal vs Croatia | 0.2758043154219311 | home_win |
| Spain vs Austria | 0.20791052089674242 | home_win |
| USA vs Bosnia & Herzegovina | 0.17600798448769142 | home_win |
| Argentina vs Cape Verde | 0.11005022703276042 | home_win |
| Australia vs Egypt | 0.2978782886831684 | home_win |
| Switzerland vs Algeria | 0.29269541178005276 | home_win |
| Colombia vs Ghana | 0.17113594867709522 | home_win |

## Guardrails

- diagnostic_only: `true`
- Dirichlet fit split: `validation`
- draw floor selected on validation
- /predict/match changed: `false`
- betting automation: `false`
