# Calibration Candidate Selection

Selected production model: v31_current.

Shadow candidate: none.

Decision reason: No candidate passed robust acceptance gates.

| Candidate | Splits | Mean Log Loss | Mean Brier | Mean Calibration Error | Max Log Loss Regret |
|---|---:|---:|---:|---:|---:|
| v31_current | 16 | 0.941468 | 0.556321 | 0.110511 | 0.000000 |
| draw_adjustment | 16 | 0.942848 | 0.557188 | 0.106691 | 0.008202 |
| temperature_by_segment | 16 | 0.947088 | 0.559417 | 0.103381 | 0.028502 |
| temperature_global | 16 | 0.951739 | 0.562629 | 0.113960 | 0.044472 |
| probability_smoothing | 16 | 0.952310 | 0.562689 | 0.113979 | 0.046254 |
| binned_isotonic | 16 | 1.027479 | 0.617077 | 0.169712 | 0.141082 |
| multinomial_logistic_calibration | 16 | 1.029418 | 0.619911 | 0.168805 | 0.150992 |

Acceptance is intentionally conservative: a calibrator must improve log loss and Brier overall, avoid worsening recent era, and avoid material per-split regret. No production probabilities were changed.
