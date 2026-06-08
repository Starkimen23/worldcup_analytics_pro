# v3.1 Weight Selection Audit

Current production weights:

- base_v3_weight: 0.78
- xg_weight: 0.14
- market_weight: 0.08

Best accepted diagnostic candidate:

- base_v3_weight: 0.66
- xg_weight: 0.16
- market_weight: 0.18
- log_loss: 1.017377
- brier_score: 0.600987
- calibration_error: 0.048272

Decision: do not auto-change production weights; candidate requires temporal-safe validation.

Reason: all metrics in this grid are based on static current ratings, so they are useful for stress diagnostics but not sufficient to claim temporal predictive lift. The current weights remain acceptable unless a temporal-safe pipeline with historical FIFA/xG/market snapshots confirms a robust gain.
