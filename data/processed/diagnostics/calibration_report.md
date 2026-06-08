# Calibration Report

v31 log_loss=1.01934, brier=0.602482, calibration_error=0.053964.

Worst buckets:

- away_win 0.70+: n=67, predicted=0.769661, observed=0.537313, gap=0.232348
- away_win 0.60-0.70: n=118, predicted=0.648373, observed=0.423729, gap=0.224644
- away_win 0.50-0.60: n=131, predicted=0.545536, observed=0.335878, gap=0.209658
- home_win 0.00-0.33: n=450, predicted=0.199515, observed=0.408889, gap=0.209374
- home_win 0.33-0.40: n=151, predicted=0.362013, observed=0.523179, gap=0.161166

Calibration interpretation:

- The current model should not claim certainty.
- Draw calibration must be monitored because Poisson models often under/over-estimate draws depending on goal-rate caps.
- Any calibration layer must improve log loss, Brier and calibration error robustly across tournaments before production use.

Simple calibrator audit:

- Temperature/isotonic/Platt were not applied in production in this run.
- Reason: current validation data is static-rating retrospective and has temporal leakage risk.
- Recommended next step: run calibration only after rolling, date-cut features are available.
