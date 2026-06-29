# P2A v4.1 Draw Threshold Optimization

generated_at: `2026-06-29T01:03:05+00:00`

## Decision

| metric | value |
| --- | --- |
| recommended_draw_threshold | 0.37 |
| selection_split | validation |
| selection_metric | macro_f1_then_draw_f1_then_accuracy |
| p2a_shadow_candidate | True |
| probabilities_changed | False |
| promote_to_production | False |

## Key Rows

| decision_policy | split | draw_threshold | accuracy | balanced_accuracy | macro_f1 | draw_f1 | draw_precision | draw_recall | predicted_draw_rate | actual_draw_rate | probability_log_loss | probability_ece |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| argmax | validation | nan | 0.567129 | 0.50734 | 0.504496 | 0.262139 | 0.305699 | 0.229444 | 0.17525 | 0.233493 | 0.918258 | 0.028276 |
| draw_threshold | validation | 0.37 | 0.550915 | 0.503249 | 0.506604 | 0.312234 | 0.29949 | 0.326111 | 0.254248 | 0.233493 | 0.918258 | 0.028276 |
| draw_threshold | test | 0.37 | 0.578663 | 0.51473 | 0.51326 | 0.254015 | 0.288709 | 0.226766 | 0.181361 | 0.230901 | 0.88095 | 0.019664 |
| argmax | test | nan | 0.591048 | 0.520411 | 0.512078 | 0.226667 | 0.304387 | 0.180563 | 0.136971 | 0.230901 | 0.88095 | 0.019664 |
| draw_threshold | validation | 0.265 | 0.414451 | 0.454092 | 0.391626 | 0.408797 | 0.269957 | 0.841667 | 0.72798 | 0.233493 | 0.918258 | 0.028276 |
| draw_threshold | validation | 0.37 | 0.550915 | 0.503249 | 0.506604 | 0.312234 | 0.29949 | 0.326111 | 0.254248 | 0.233493 | 0.918258 | 0.028276 |

## Validation Sweep

| draw_threshold | accuracy | macro_f1 | draw_f1 | predicted_draw_rate |
| --- | --- | --- | --- | --- |
| 0.2 | 0.340771 | 0.293729 | 0.402608 | 0.860682 |
| 0.205 | 0.344403 | 0.299175 | 0.402101 | 0.853029 |
| 0.21 | 0.350629 | 0.307298 | 0.403133 | 0.84317 |
| 0.215 | 0.35504 | 0.314008 | 0.403785 | 0.835647 |
| 0.22 | 0.35958 | 0.320683 | 0.403769 | 0.826696 |
| 0.225 | 0.36412 | 0.327543 | 0.403552 | 0.818264 |
| 0.23 | 0.371644 | 0.337817 | 0.404545 | 0.805422 |
| 0.235 | 0.376832 | 0.345099 | 0.404086 | 0.795045 |
| 0.24 | 0.383448 | 0.352565 | 0.406262 | 0.785705 |
| 0.245 | 0.388766 | 0.359273 | 0.406836 | 0.775976 |
| 0.25 | 0.394604 | 0.366411 | 0.406718 | 0.762875 |
| 0.255 | 0.400441 | 0.374042 | 0.407685 | 0.752238 |
| 0.26 | 0.406668 | 0.382008 | 0.407826 | 0.741082 |
| 0.265 | 0.414451 | 0.391626 | 0.408797 | 0.72798 |
| 0.27 | 0.41951 | 0.39829 | 0.408787 | 0.717214 |
| 0.275 | 0.425088 | 0.405152 | 0.407915 | 0.703982 |
| 0.28 | 0.431314 | 0.41287 | 0.406637 | 0.689065 |
| 0.285 | 0.437151 | 0.420209 | 0.403433 | 0.673239 |
| 0.29 | 0.444026 | 0.428321 | 0.403263 | 0.656895 |
| 0.295 | 0.451161 | 0.436202 | 0.402852 | 0.639772 |
| 0.3 | 0.458295 | 0.444153 | 0.402182 | 0.622519 |
| 0.305 | 0.464003 | 0.450667 | 0.398883 | 0.602283 |
| 0.31 | 0.471527 | 0.458932 | 0.397458 | 0.583085 |
| 0.315 | 0.480607 | 0.468248 | 0.396937 | 0.562589 |
| 0.32 | 0.485407 | 0.472481 | 0.388889 | 0.537035 |
| 0.325 | 0.491633 | 0.477506 | 0.383624 | 0.511091 |
| 0.33 | 0.499027 | 0.483466 | 0.379009 | 0.478402 |
| 0.335 | 0.507589 | 0.488987 | 0.374403 | 0.445583 |
| 0.34 | 0.517836 | 0.496829 | 0.374106 | 0.419769 |
| 0.345 | 0.523414 | 0.499728 | 0.368724 | 0.396939 |
| 0.35 | 0.526787 | 0.500851 | 0.360656 | 0.375795 |
| 0.355 | 0.533403 | 0.503816 | 0.352389 | 0.347386 |
| 0.36 | 0.536775 | 0.503714 | 0.338397 | 0.321572 |
| 0.365 | 0.544688 | 0.506145 | 0.325094 | 0.286029 |
| 0.37 | 0.550915 | 0.506604 | 0.312234 | 0.254248 |
| 0.375 | 0.557919 | 0.505777 | 0.292431 | 0.218965 |
| 0.38 | 0.561162 | 0.502147 | 0.273504 | 0.191465 |
| 0.385 | 0.56674 | 0.499192 | 0.252813 | 0.158516 |
| 0.39 | 0.571021 | 0.489951 | 0.212376 | 0.120768 |
| 0.395 | 0.574134 | 0.483319 | 0.184519 | 0.098327 |
| 0.4 | 0.576728 | 0.478123 | 0.162628 | 0.082371 |

## Current Fixtures Decision Layer

| fixture | p_draw_model | argmax_decision | threshold_decision | decision_changed |
| --- | --- | --- | --- | --- |
| South Africa vs Canada | 0.3468189974775242 | away_win | away_win | False |
| Brazil vs Japan | 0.3536211782742003 | home_win | home_win | False |
| Germany vs Paraguay | 0.3041991657982662 | home_win | home_win | False |
| Ivory Coast vs Norway | 0.2238689156172563 | away_win | away_win | False |
| France vs Sweden | 0.2182786113835858 | home_win | home_win | False |
| Netherlands vs Morocco | 0.3643611759333057 | draw | away_win | True |
| Belgium vs Senegal | 0.3439539934494536 | home_win | home_win | False |
| England vs DR Congo | 0.2316505136704864 | home_win | home_win | False |
| Mexico vs Ecuador | 0.3278430416869833 | home_win | home_win | False |
| Portugal vs Croatia | 0.3352015011723706 | home_win | home_win | False |
| Spain vs Austria | 0.2523381099125388 | home_win | home_win | False |
| USA vs Bosnia & Herzegovina | 0.2397428055439169 | home_win | home_win | False |
| Argentina vs Cape Verde | 0.1432300069070748 | home_win | home_win | False |
| Australia vs Egypt | 0.3593385749333083 | draw | home_win | True |
| Switzerland vs Algeria | 0.3543971585683994 | home_win | home_win | False |
| Colombia vs Ghana | 0.2125651104482044 | home_win | home_win | False |

## Interpretation

- This is a decision-layer audit only; model probabilities, log loss, and ECE are unchanged.
- Low draw thresholds maximize Draw F1 but overpredict draws heavily.
- The recommended threshold is selected on validation macro F1 with draw F1 as a tiebreaker.
- This can improve hard-label draw detection without pretending calibration improved.

## Guardrails

- diagnostic_only: `true`
- production endpoint touched: `false`
- /predict/match changed: `false`
- betting automation: `false`
