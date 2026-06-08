# Model Retrain Recommendation

Recommendation: keep v3.1 as the production model for now.

Reason: candidates trained from scratch either inherit static feature leakage risk, use only limited train-era historical aggregates, or are not robust enough to replace v3.1. No calibration shadow candidate passed the robust gates; production remains unchanged.

| Candidate | Splits | Accuracy | Log Loss | Brier | Calibration Error |
|---|---:|---:|---:|---:|---:|
| v31_current | 16 | 0.572266 | 0.941465 | 0.556322 | 0.110511 |
| calibrated_v31_candidate | 16 | 0.572266 | 0.941468 | 0.556321 | 0.110511 |
| poisson_recalibrated_candidate | 16 | 0.572266 | 0.941468 | 0.556321 | 0.110511 |
| logistic_multiclass_static_features | 16 | 0.482422 | 1.051765 | 0.632227 | 0.154207 |
| historical_train_only_softmax | 16 | 0.475586 | 1.076528 | 0.639301 | 0.159488 |
| regularized_multinomial_logistic_static_features | 16 | 0.455078 | 1.080173 | 0.654575 | 0.157954 |

Gradient boosting was skipped because the project does not include a lightweight dependency for it and adding one would violate the current constraints.

Next scientific step: build rolling as-of feature snapshots for FIFA, Elo, xG and market value, then re-run model selection on those temporal-safe features.
