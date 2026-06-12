# Draft Analytica V4.1 Calibration Notes

Generated: 2026-06-12

## Objective

V4.1 addresses two coupled issues found in V4:

- Home-win argmax bias.
- Draw blindness.

The model keeps the V4 feature set unchanged and adjusts only the training objective:

- `home_win` class weight: `0.82`
- `draw` class weight: `1.55`
- `away_win` class weight: `1.10`
- validation temperature: `0.8`

Temperature selection is validation-based. V4.1 first enforces the ECE guardrail, then selects the lowest validation log loss among calibrated candidates.

## Acceptance Criteria

Source: `data/processed/v4/diagnostics/v4_1_weighted_softmax_acceptance.csv`

| Check | Value | Target | Status |
|---|---:|---:|---|
| Validation non-neutral HW argmax | 0.565399 | <= 0.58 | Pass |
| Validation draw F1 | 0.262139 | >= 0.22 | Pass |
| Validation ECE | 0.028276 | <= 0.030 | Pass |

## Test Metrics

Source: `data/processed/v4/diagnostics/v4_1_weighted_softmax_metrics.csv`

| Split | Accuracy | Balanced Accuracy | Log Loss | Brier | ECE | Draw F1 |
|---|---:|---:|---:|---:|---:|---:|
| Validation | 0.567129 | 0.507340 | 0.918258 | 0.539524 | 0.028276 | 0.262139 |
| Test | 0.590825 | 0.520210 | 0.880357 | 0.516701 | 0.019873 | 0.227288 |

## Knockout Product Rule

Group-stage matches should expose 1X2 probabilities:

- `P(team_a_win_90)`
- `P(draw_90)`
- `P(team_b_win_90)`

Knockout matches should expose qualification probability as the primary product metric:

```text
P(A qualifies) = P(A wins in 90') + P(draw in 90') * P(A wins extra time or penalties | draw in 90')
```

The conditional tiebreak term uses a conservative Elo-style prior bounded near a coin flip. The implementation lives in `src/simulation/knockout_probabilities.py`.

## Production Notes

- V4.1 is the default match predictor version: `v4_1_weighted_softmax_elo_form`.
- Legacy V4 remains supported as `v4_trained_softmax_elo_form`.
- Scorelines, expected goals and heatmaps still use Poisson v3.1 as an auxiliary scoreline engine.
