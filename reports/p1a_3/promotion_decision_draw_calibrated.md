# P1A.3 — promotion decision draw-calibrated

## SHADOW_ONLY

Calibrador: `blend_with_draw_constraint` `{'v4_1_weight': 0.95}`.

| Gate | Resultado |
|---|---|
| test_draw_f1_within_10pct | PASS |
| test_draw_recall_within_15pct | PASS |
| test_log_loss_not_worse | PASS |
| test_brier_not_worse | PASS |
| test_ece_within_10pct | FAIL |
| validation_and_test_log_loss_stable | PASS |
| validation_and_test_brier_stable | PASS |

Recomendación: `v4_1_for_1x2_plus_poisson_calibrated_v3_for_scorelines`.

Producción permanece v4.1 + Poisson v3.1. Ningún usuario queda activado desde P1A.3.
