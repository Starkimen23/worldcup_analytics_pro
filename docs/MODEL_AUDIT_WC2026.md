# MODEL AUDIT WC2026

## 1. Executive Summary

The model is a reasonable probabilistic product model for WC2026 when presented honestly: it combines ranking/history with optional xG and market value coverage. It is not a certainty engine and should not be marketed as betting advice.

The main model-risk issue is evaluation leakage: historical backtests that use current FIFA rankings, current market values or full-history xG are retrospective diagnostics, not strict temporal validation.

## 2. Current Model State

- v3 is FIFA-dominant with small supporting historical/Elo/data-quality signals.
- v3.1 overlays xG and market value conservatively on top of v3.
- Poisson/Monte Carlo converts ratings into 1X2 probabilities and scorelines.
- Fallback to v3 remains necessary because advanced data coverage is partial.
- `backend.services.model_service.DEFAULT_MODEL_VERSION` resolves to `ensemble_v3_1` for Poisson-only compatibility routes; the canonical 1X2 predictor is v4.1.
- `backend.services.explainability_service.explain_match_prediction()` provides structured drivers, risks and data coverage for Match Center/report use.

## 3. Data Used

Audited datasets: 45

See `data/processed/diagnostics/data_inventory_model_audit.csv`.

## 4. Current Features

- FIFA/ranking.
- Elo/internal power.
- Historical goals for/against.
- xG for/against/diff when StatsBomb coverage exists.
- Shots/goals per match from StatsBomb coverage.
- Squad/player market values from dcaribou/transfermarkt-datasets.
- Coverage/reliability fields.

## 5. Coverage

- Teams in ratings: 221
- Teams with xG: 43
- Teams with market value: 115
- Teams fallback to v3: 104

## 6. Risks

- HIGH temporal leakage in historical evaluation unless rolling features are built.
- Medium market-value bias toward players visible in European club markets.
- xG coverage is partial, not universal.
- FIFA-dominant v3 can over-rank current strong teams when validating old tournaments.

## 7. Leakage Audit

See `leakage_audit_report.md`. Main conclusion: do not claim robust historical predictive lift from static-rating backtests.

## 8. Baselines

- elo_power_only: accuracy=0.575321, log_loss=0.956681, brier=0.562066, calibration_error=0.03757
- poisson_rating_v2: accuracy=0.535185, log_loss=0.983645, brier=0.579435, calibration_error=0.035364
- poisson_base: accuracy=0.536859, log_loss=0.99151, brier=0.585488, calibration_error=0.040702
- fifa_only: accuracy=0.516026, log_loss=1.015372, brier=0.601544, calibration_error=0.030077
- market_value_only: accuracy=0.538462, log_loss=1.016752, brier=0.600785, calibration_error=0.062757

See `model_baseline_comparison.csv` and `.md`.

## 9. Backtests

Generated:

- `backtest_temporal.csv`
- `backtest_leave_tournament_out.csv`
- `backtest_recent_era.csv`
- `backtest_coverage_segments.csv`
- `backtest_stress_segments.csv`

These are labeled static-rating diagnostics because true rolling training snapshots are not yet available.

## 10. Calibration

See `calibration_buckets.csv` and `calibration_report.md`.

## 11. Weights Selected

Current v3.1 weights 0.78/0.14/0.08: accuracy=0.526442, log_loss=1.01934, brier=0.602482, calibration_error=0.053964.

No production weight change is recommended from this audit alone.

## 12. Simulator Validation

Validated sampled score matrices and 1X2 probability sums. See `simulation_validation_report.md` and `score_matrix_validation.csv`.

## 13. Honest Limitations

- Not all teams have xG.
- Not all teams have market value coverage.
- Historical validation currently has temporal leakage risk.
- Market value is not the same as team performance.
- xG from open data is tournament/provider limited.

## 14. Recommendations Before Selling

- Use conservative claims.
- Keep disclaimers visible.
- Monitor real checkout users' trust by showing coverage limitations in match explanations.
- Build rolling historical features before claiming rigorous out-of-sample superiority.
- Align product defaults so public premium pages consistently request the same model version.

## 15. Recommendations For Live World Cup

- Add current injuries/suspensions with source timestamps.
- Add lineup-aware signals only after official lineups are known.
- Separate pre-match and live models.
- Version all inputs by refresh timestamp.

## 16. What To Say And Not Say Commercially

### Claims permitidos

- "Modelo probabilistico."
- "Usa ranking, historico, xG y valor de plantilla cuando hay cobertura."
- "El softmax v4.1 base usa calibracion por temperatura en un split temporal; los postprocesos y la capa Poisson se reportan por separado."
- "No garantiza resultados."

### Claims prohibidos

- "Predice con certeza."
- "Garantiza apuestas."
- "Siempre acierta."
- "Usa xG para todas las selecciones si no hay cobertura completa."
