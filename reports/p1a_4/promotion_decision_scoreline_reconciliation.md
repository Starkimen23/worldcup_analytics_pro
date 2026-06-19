# P1A.4 — promotion decision scoreline reconciliation

## CANARY_USER_OPTION

Candidate: `goal_model_p1a_2_reconciled_v1`.

| Gate | Result |
|---|---|
| validation_1x2_exact_vs_v4_1 | PASS |
| validation_draw_exact_vs_v4_1 | PASS |
| validation_matrix_sum_is_one | PASS |
| validation_goal_metric_improves_v31 | PASS |
| test_1x2_exact_vs_v4_1 | PASS |
| test_draw_exact_vs_v4_1 | PASS |
| test_matrix_sum_is_one | PASS |
| test_goal_metric_improves_v31 | PASS |
| candidate_lambdas_within_trained_bounds | PASS |
| canary_top_k_improves_validation_and_test | PASS |
| canary_total_goals_calibration_improves_validation_and_test | FAIL |

`default_scoreline_ready=false`. Manual review and robust served backtesting remain mandatory for default promotion.

Public production remains v4.1 1X2 + Poisson v3.1 scorelines. No user is activated by this decision.
