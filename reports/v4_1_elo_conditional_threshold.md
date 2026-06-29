# P2F v4.1 ELO-conditional Draw Threshold

generated_at: `2026-06-29T02:05:01+00:00`

## Decision

| metric | value |
| --- | --- |
| selected_close_threshold | 0.325 |
| selected_medium_threshold | 0.375 |
| lopsided_policy | argmax |
| p2f_shadow_candidate | True |
| production_decision_policy_version | p2f_2026_06_29 |
| probabilities_changed | False |
| promote_to_production | True |
| diagnostic_only | False |

## Key Rows

| policy | split | close_threshold | medium_threshold | accuracy | macro_f1 | draw_f1 | draw_precision | draw_recall | predicted_draw_rate | actual_draw_rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| argmax | validation | nan | nan | 0.567129 | 0.504496 | 0.262139 | 0.305699 | 0.229444 | 0.17525 | 0.233493 |
| p2a_flat_0_37 | validation | 0.37 | 0.37 | 0.550915 | 0.506604 | 0.312234 | 0.29949 | 0.326111 | 0.254248 | 0.233493 |
| heuristic_elo_0_31_0_37 | validation | 0.31 | 0.37 | 0.544169 | 0.513039 | 0.341669 | 0.294877 | 0.406111 | 0.321572 | 0.233493 |
| grid_elo_conditional | validation | 0.325 | 0.375 | 0.550006 | 0.515568 | 0.336817 | 0.299352 | 0.385 | 0.300298 | 0.233493 |
| grid_elo_conditional | test | 0.325 | 0.375 | 0.571429 | 0.523739 | 0.297025 | 0.289606 | 0.304833 | 0.243041 | 0.230901 |
| argmax | test | nan | nan | 0.591048 | 0.512078 | 0.226667 | 0.304387 | 0.180563 | 0.136971 | 0.230901 |
| p2a_flat_0_37 | test | 0.37 | 0.37 | 0.578663 | 0.51326 | 0.254015 | 0.288709 | 0.226766 | 0.181361 | 0.230901 |

## Top Validation Policies

| close_threshold | medium_threshold | accuracy | macro_f1 | draw_f1 | predicted_draw_rate |
| --- | --- | --- | --- | --- | --- |
| 0.325 | 0.375 | 0.550006 | 0.515568 | 0.336817 | 0.300298 |
| 0.32 | 0.375 | 0.549617 | 0.515551 | 0.3376 | 0.303671 |
| 0.315 | 0.375 | 0.548969 | 0.515142 | 0.337906 | 0.305487 |
| 0.33 | 0.375 | 0.550655 | 0.514862 | 0.334076 | 0.290699 |
| 0.305 | 0.375 | 0.54832 | 0.514681 | 0.338136 | 0.306655 |
| 0.32 | 0.385 | 0.553379 | 0.514608 | 0.321355 | 0.27189 |
| 0.325 | 0.385 | 0.553768 | 0.514548 | 0.320413 | 0.268517 |
| 0.31 | 0.375 | 0.54819 | 0.514491 | 0.337419 | 0.306265 |
| 0.34 | 0.375 | 0.55312 | 0.514315 | 0.328641 | 0.273317 |
| 0.3 | 0.375 | 0.547931 | 0.514308 | 0.337812 | 0.307173 |
| 0.315 | 0.385 | 0.552731 | 0.514247 | 0.321739 | 0.273706 |
| 0.325 | 0.37 | 0.545985 | 0.514167 | 0.341129 | 0.315605 |
| 0.295 | 0.375 | 0.547801 | 0.51416 | 0.33765 | 0.307433 |
| 0.32 | 0.37 | 0.545596 | 0.514122 | 0.341864 | 0.318978 |
| 0.29 | 0.375 | 0.547542 | 0.513921 | 0.337488 | 0.307692 |
| 0.335 | 0.375 | 0.551693 | 0.513875 | 0.329281 | 0.278635 |
| 0.345 | 0.375 | 0.553379 | 0.513829 | 0.327235 | 0.269944 |
| 0.305 | 0.385 | 0.552082 | 0.513822 | 0.322021 | 0.274874 |
| 0.315 | 0.37 | 0.544947 | 0.513696 | 0.342148 | 0.320794 |
| 0.32 | 0.38 | 0.550136 | 0.51364 | 0.32821 | 0.289791 |

## Current Fixtures

| fixture | elo_segment | p_draw_model | argmax_decision | p2a_flat_decision | elo_conditional_decision | decision_changed_vs_p2a |
| --- | --- | --- | --- | --- | --- | --- |
| South Africa vs Canada | lopsided | 0.3468189974775242 | away_win | away_win | away_win | False |
| Brazil vs Japan | close | 0.3536211782742003 | home_win | home_win | draw | True |
| Germany vs Paraguay | lopsided | 0.3041991657982662 | home_win | home_win | home_win | False |
| Ivory Coast vs Norway | lopsided | 0.2238689156172563 | away_win | away_win | away_win | False |
| France vs Sweden | lopsided | 0.2182786113835858 | home_win | home_win | home_win | False |
| Netherlands vs Morocco | close | 0.3643611759333057 | draw | away_win | draw | True |
| Belgium vs Senegal | medium | 0.3439539934494536 | home_win | home_win | home_win | False |
| England vs DR Congo | lopsided | 0.2316505136704864 | home_win | home_win | home_win | False |
| Mexico vs Ecuador | medium | 0.3278430416869833 | home_win | home_win | home_win | False |
| Portugal vs Croatia | medium | 0.3352015011723706 | home_win | home_win | home_win | False |
| Spain vs Austria | lopsided | 0.2523381099125388 | home_win | home_win | home_win | False |
| USA vs Bosnia & Herzegovina | lopsided | 0.2397428055439169 | home_win | home_win | home_win | False |
| Argentina vs Cape Verde | lopsided | 0.1432300069070748 | home_win | home_win | home_win | False |
| Australia vs Egypt | medium | 0.3593385749333083 | draw | home_win | home_win | False |
| Switzerland vs Algeria | medium | 0.3543971585683994 | home_win | home_win | home_win | False |
| Colombia vs Ghana | lopsided | 0.2125651104482044 | home_win | home_win | home_win | False |

## Guardrails

- decision layer only; probabilities unchanged
- selected on validation only
- lopsided fixtures use argmax
- diagnostic_only: `true`
- /predict/match changed: `false`
- betting automation: `false`
