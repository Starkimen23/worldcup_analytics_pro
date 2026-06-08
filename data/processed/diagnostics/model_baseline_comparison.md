# Model Baseline Comparison

These are static-rating retrospective diagnostics, not leakage-free temporal proof.

| Model | Matches | Accuracy | Balanced Accuracy | Log Loss | Brier | Calibration Error |
|---|---:|---:|---:|---:|---:|---:|
| elo_power_only | 1248 | 0.575321 | 0.474696 | 0.956681 | 0.562066 | 0.03757 |
| poisson_rating_v2 | 1080 | 0.535185 | 0.445862 | 0.983645 | 0.579435 | 0.035364 |
| poisson_base | 1248 | 0.536859 | 0.446885 | 0.99151 | 0.585488 | 0.040702 |
| fifa_only | 1248 | 0.516026 | 0.429923 | 1.015372 | 0.601544 | 0.030077 |
| market_value_only | 1248 | 0.538462 | 0.444821 | 1.016752 | 0.600785 | 0.062757 |
| xg_only | 1248 | 0.529647 | 0.436625 | 1.018214 | 0.60419 | 0.048836 |
| v31 | 1248 | 0.526442 | 0.44077 | 1.01934 | 0.602482 | 0.053964 |
| v3 | 1248 | 0.515224 | 0.430542 | 1.024682 | 0.606088 | 0.039238 |
| random | 1248 | 0.334135 | 0.334966 | 1.098612 | 0.666667 | 0.000801 |

Interpretation:

- Random is the floor.
- FIFA/Elo/market/xG-only baselines test signal families.
- v3/v3.1 are evaluated with the production Poisson wrapper.
- Random uses uniform 1/3 probabilities and a fixed-seed random class draw for accuracy, avoiding argmax home-team tie bias.
- If v3.1 improves accuracy but worsens log loss or calibration materially, it should not be accepted.
