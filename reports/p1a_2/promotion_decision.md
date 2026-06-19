# P1A.2 — promotion decision

## SHADOW_ONLY

Blend elegido: `0.4 * v4.1 + 0.6 * goal_model`.

| Gate | Resultado |
|---|---|
| test_log_loss_not_worse | PASS |
| test_brier_not_worse | PASS |
| test_ece_within_10pct | PASS |
| draw_f1_not_relevantly_lower | FAIL |
| lambda_bounds_safe | PASS |
| goal_model_improves_v31_strongly | PASS |

Capped at EXPERIMENTAL_ADMIN because the Poisson v3.1 goal benchmark is current-snapshot/leakage-prone and no live shadow evidence exists yet.

Los estados `CANARY_USER_OPTION` y `DEFAULT_READY` quedan bloqueados hasta disponer de shadow predictions reales y benchmark de goles point-in-time contra producción.
