# P2E v4.1 Draw Probability Offset Audit

generated_at: `2026-06-29T01:15:37+00:00`

## Decision

| metric | value |
| --- | --- |
| selected_draw_offset | 0.075 |
| p2e_probability_approved | False |
| p2e_decision_candidate | True |
| promote_to_production | False |
| reason | Positive draw offset improves validation hard-label metrics, but probability guardrails fail; keep as diagnostic decision challenger, not probabilistic production. |

## Key Rows

| split | draw_offset | accuracy | balanced_accuracy | macro_f1 | draw_f1 | draw_precision | draw_recall | predicted_draw_rate | actual_draw_rate | log_loss | ece | draw_calibration_gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| validation | 0.0 | 0.567129 | 0.50734 | 0.504496 | 0.262139 | 0.305699 | 0.229444 | 0.17525 | 0.233493 | 0.918258 | 0.028276 | 0.070492 |
| validation | 0.075 | 0.547412 | 0.511052 | 0.514969 | 0.343273 | 0.297275 | 0.406111 | 0.318978 | 0.233493 | 0.940338 | 0.064111 | 0.119052 |
| test | 0.0 | 0.591048 | 0.520411 | 0.512078 | 0.226667 | 0.304387 | 0.180563 | 0.136971 | 0.230901 | 0.88095 | 0.019664 | 0.057899 |
| test | 0.075 | 0.565297 | 0.518044 | 0.523227 | 0.314873 | 0.289076 | 0.345725 | 0.27615 | 0.230901 | 0.901465 | 0.067855 | 0.107518 |
| validation | 0.08 | 0.545207 | 0.50985 | 0.513814 | 0.344444 | 0.295238 | 0.413333 | 0.326891 | 0.233493 | 0.942007 | 0.06713 | 0.122049 |
| validation | 0.0 | 0.567129 | 0.50734 | 0.504496 | 0.262139 | 0.305699 | 0.229444 | 0.17525 | 0.233493 | 0.918258 | 0.028276 | 0.070492 |

## P2E vs P2A

| method | split | parameter | macro_f1 | draw_f1 | accuracy | ece |
| --- | --- | --- | --- | --- | --- | --- |
| P2A threshold | validation | 0.37 | 0.506604 | 0.312234 | 0.550915 | 0.028276 |
| P2A threshold | test | 0.37 | 0.51326 | 0.254015 | 0.578663 | 0.019664 |
| P2E offset | validation | 0.075 | 0.514969 | 0.343273 | 0.547412 | 0.064111 |
| P2E offset | test | 0.075 | 0.523227 | 0.314873 | 0.565297 | 0.067855 |

## Validation Offset Sweep

| draw_offset | accuracy | macro_f1 | draw_f1 | predicted_draw_rate | log_loss | ece | draw_calibration_gap |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0.0 | 0.567129 | 0.504496 | 0.262139 | 0.17525 | 0.918258 | 0.028276 | 0.070492 |
| 0.005 | 0.565962 | 0.506707 | 0.273261 | 0.186146 | 0.919502 | 0.031228 | 0.073955 |
| 0.01 | 0.565054 | 0.508846 | 0.281665 | 0.196653 | 0.920788 | 0.034322 | 0.077384 |
| 0.015 | 0.563886 | 0.509977 | 0.2874 | 0.206123 | 0.922112 | 0.035997 | 0.080778 |
| 0.02 | 0.5622 | 0.510527 | 0.294202 | 0.216241 | 0.923473 | 0.037678 | 0.08414 |
| 0.025 | 0.559735 | 0.510291 | 0.298389 | 0.22558 | 0.924869 | 0.041318 | 0.087468 |
| 0.03 | 0.558179 | 0.510787 | 0.304456 | 0.23518 | 0.926297 | 0.043801 | 0.090765 |
| 0.035 | 0.557141 | 0.511528 | 0.31012 | 0.243352 | 0.927755 | 0.046157 | 0.094029 |
| 0.04 | 0.555584 | 0.511848 | 0.314469 | 0.252432 | 0.929242 | 0.049806 | 0.097262 |
| 0.045 | 0.554936 | 0.513294 | 0.319895 | 0.262031 | 0.930756 | 0.051252 | 0.100464 |
| 0.05 | 0.553249 | 0.513101 | 0.322034 | 0.271631 | 0.932296 | 0.054515 | 0.103636 |
| 0.055 | 0.552082 | 0.513564 | 0.326273 | 0.28097 | 0.933861 | 0.056742 | 0.106778 |
| 0.06 | 0.550525 | 0.513316 | 0.329196 | 0.289013 | 0.935448 | 0.05884 | 0.109889 |
| 0.065 | 0.550006 | 0.514337 | 0.33593 | 0.29939 | 0.937058 | 0.059639 | 0.112972 |
| 0.07 | 0.54858 | 0.514458 | 0.33891 | 0.309249 | 0.938688 | 0.061486 | 0.116026 |
| 0.075 | 0.547412 | 0.514969 | 0.343273 | 0.318978 | 0.940338 | 0.064111 | 0.119052 |
| 0.08 | 0.545207 | 0.513814 | 0.344444 | 0.326891 | 0.942007 | 0.06713 | 0.122049 |

## Current Fixtures Offset Decisions

| fixture | p_draw_v4_1_raw | p_draw_offset | argmax_decision_raw | argmax_decision_offset | decision_changed |
| --- | --- | --- | --- | --- | --- |
| South Africa vs Canada | 0.3468189974775242 | 0.3923897650953713 | away_win | away_win | False |
| Brazil vs Japan | 0.3536211782742003 | 0.398717375138791 | home_win | draw | True |
| Germany vs Paraguay | 0.3041991657982662 | 0.3527434100448988 | home_win | home_win | False |
| Ivory Coast vs Norway | 0.2238689156172563 | 0.27801759592302916 | away_win | away_win | False |
| France vs Sweden | 0.2182786113835858 | 0.27281731291496353 | home_win | home_win | False |
| Netherlands vs Morocco | 0.3643611759333057 | 0.40870807063563325 | draw | draw | False |
| Belgium vs Senegal | 0.3439539934494536 | 0.3897246450692592 | home_win | home_win | False |
| England vs DR Congo | 0.2316505136704864 | 0.285256291786499 | home_win | home_win | False |
| Mexico vs Ecuador | 0.3278430416869833 | 0.3747377131971938 | home_win | home_win | False |
| Portugal vs Croatia | 0.3352015011723706 | 0.3815827917882517 | home_win | home_win | False |
| Spain vs Austria | 0.2523381099125388 | 0.30450056736050124 | home_win | home_win | False |
| USA vs Bosnia & Herzegovina | 0.2397428055439169 | 0.29278400515713204 | home_win | home_win | False |
| Argentina vs Cape Verde | 0.1432300069070748 | 0.20300465758797656 | home_win | home_win | False |
| Australia vs Egypt | 0.3593385749333083 | 0.4040358836588915 | draw | draw | False |
| Switzerland vs Algeria | 0.3543971585683994 | 0.3994392172729297 | home_win | draw | True |
| Colombia vs Ghana | 0.2125651104482044 | 0.26750242832391113 | home_win | home_win | False |

## Interpretation

- Positive draw offsets are useful as a hard-label challenger, but they alter probabilities.
- If log loss/ECE/draw gap worsen, this should not become a probabilistic production layer.
- P2A remains cleaner when the goal is only decision-layer draw recall.

## Guardrails

- diagnostic_only: `true`
- /predict/match changed: `false`
- production promotion: `false`
- betting automation: `false`
