# P1A.4 — scoreline reconciliation evaluation

Common v4.1/P1A.2/v3.1 evaluation: validation=6848, test=7304.

The reconciled candidate takes 1X2 only from v4.1 and preserves the P1A.2 goal-model scoreline shape conditionally inside home/draw/away buckets.

| Variant | Split | 1X2 LL | Brier | ECE | Draw F1 | Goal LL | Goal RMSE | Goal MAE | Top-1 | Top-3 | Total calibration MAE | Max 1X2 diff |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| production_v4_1_poisson_v3_1 | validation | 0.916570 | 0.539494 | 0.026773 | 0.263836 | -3.057586 | 1.341388 | 0.997548 | 0.115654 | 0.323598 | 0.122401 | 0.000e+00 |
| v4_1_goal_model_p1a_2_reconciled_v1 | validation | 0.916570 | 0.539494 | 0.026773 | 0.263836 | -2.852581 | 1.210008 | 0.908976 | 0.135368 | 0.363756 | 0.072392 | 4.441e-16 |
| goal_model_p1a_2_unreconciled | validation | 0.908158 | 0.536264 | 0.015273 | 0.000000 | -2.844167 | 1.218194 | 0.916919 | 0.145298 | 0.374562 | 0.085357 | 5.048e-01 |
| poisson_v3_1_pure | validation | 1.011288 | 0.600720 | 0.047541 | 0.001221 | -3.057586 | 1.341388 | 0.997548 | 0.115654 | 0.323598 | 0.122401 | 9.264e-01 |
| production_v4_1_poisson_v3_1 | test | 0.877476 | 0.516819 | 0.019575 | 0.229378 | -3.069929 | 1.366990 | 1.002808 | 0.122262 | 0.341457 | 0.088556 | 0.000e+00 |
| v4_1_goal_model_p1a_2_reconciled_v1 | test | 0.877476 | 0.516819 | 0.019575 | 0.229378 | -2.867815 | 1.229128 | 0.922424 | 0.137048 | 0.371577 | 0.120129 | 4.441e-16 |
| goal_model_p1a_2_unreconciled | test | 0.880760 | 0.518912 | 0.011649 | 0.002296 | -2.871085 | 1.239812 | 0.933681 | 0.138007 | 0.370893 | 0.142376 | 2.775e-01 |
| poisson_v3_1_pure | test | 0.974916 | 0.576873 | 0.072719 | 0.000000 | -3.069929 | 1.366990 | 1.002808 | 0.122262 | 0.341457 | 0.088556 | 8.878e-01 |

## Selected scoreline probabilities

| Variant | Split | Scoreline | Mean probability | Min | Max |
|---|---|---|---:|---:|---:|
| production_v4_1_poisson_v3_1 | validation | 0-0 | 0.076390 | 0.026421 | 0.529406 |
| production_v4_1_poisson_v3_1 | validation | 1-1 | 0.115069 | 0.035205 | 0.135291 |
| production_v4_1_poisson_v3_1 | validation | 2-1 | 0.076088 | 0.004860 | 0.099564 |
| production_v4_1_poisson_v3_1 | validation | 1-0 | 0.097563 | 0.015277 | 0.286391 |
| production_v4_1_poisson_v3_1 | validation | 0-1 | 0.095265 | 0.013011 | 0.282201 |
| v4_1_goal_model_p1a_2_reconciled_v1 | validation | 0-0 | 0.103429 | 0.003375 | 0.192324 |
| v4_1_goal_model_p1a_2_reconciled_v1 | validation | 1-1 | 0.144458 | 0.002700 | 0.207614 |
| v4_1_goal_model_p1a_2_reconciled_v1 | validation | 2-1 | 0.066729 | 0.000104 | 0.117452 |
| v4_1_goal_model_p1a_2_reconciled_v1 | validation | 1-0 | 0.096892 | 0.000138 | 0.216707 |
| v4_1_goal_model_p1a_2_reconciled_v1 | validation | 0-1 | 0.075311 | 0.000031 | 0.310878 |
| goal_model_p1a_2_unreconciled | validation | 0-0 | 0.080892 | 0.005570 | 0.164993 |
| goal_model_p1a_2_unreconciled | validation | 1-1 | 0.111640 | 0.013088 | 0.142167 |
| goal_model_p1a_2_unreconciled | validation | 2-1 | 0.083144 | 0.003541 | 0.105876 |
| goal_model_p1a_2_unreconciled | validation | 1-0 | 0.119293 | 0.005001 | 0.202192 |
| goal_model_p1a_2_unreconciled | validation | 0-1 | 0.075188 | 0.002975 | 0.164716 |
| poisson_v3_1_pure | validation | 0-0 | 0.076390 | 0.026421 | 0.529406 |
| poisson_v3_1_pure | validation | 1-1 | 0.115069 | 0.035205 | 0.135291 |
| poisson_v3_1_pure | validation | 2-1 | 0.076088 | 0.004860 | 0.099564 |
| poisson_v3_1_pure | validation | 1-0 | 0.097563 | 0.015277 | 0.286391 |
| poisson_v3_1_pure | validation | 0-1 | 0.095265 | 0.013011 | 0.282201 |
| production_v4_1_poisson_v3_1 | test | 0-0 | 0.075823 | 0.025930 | 0.387825 |
| production_v4_1_poisson_v3_1 | test | 1-1 | 0.115672 | 0.042763 | 0.135291 |
| production_v4_1_poisson_v3_1 | test | 2-1 | 0.077302 | 0.005828 | 0.099560 |
| production_v4_1_poisson_v3_1 | test | 1-0 | 0.098733 | 0.016072 | 0.286391 |
| production_v4_1_poisson_v3_1 | test | 0-1 | 0.093640 | 0.015031 | 0.282201 |
| v4_1_goal_model_p1a_2_reconciled_v1 | test | 0-0 | 0.091535 | 0.003074 | 0.202523 |
| v4_1_goal_model_p1a_2_reconciled_v1 | test | 1-1 | 0.136256 | 0.002459 | 0.212571 |
| v4_1_goal_model_p1a_2_reconciled_v1 | test | 2-1 | 0.066579 | 0.000053 | 0.116835 |
| v4_1_goal_model_p1a_2_reconciled_v1 | test | 1-0 | 0.090566 | 0.000077 | 0.242506 |
| v4_1_goal_model_p1a_2_reconciled_v1 | test | 0-1 | 0.069061 | 0.000028 | 0.221262 |
| goal_model_p1a_2_unreconciled | test | 0-0 | 0.072395 | 0.004800 | 0.182017 |
| goal_model_p1a_2_unreconciled | test | 1-1 | 0.105489 | 0.013088 | 0.142184 |
| goal_model_p1a_2_unreconciled | test | 2-1 | 0.081681 | 0.003406 | 0.105874 |
| goal_model_p1a_2_unreconciled | test | 1-0 | 0.109899 | 0.004925 | 0.215396 |
| goal_model_p1a_2_unreconciled | test | 0-1 | 0.069599 | 0.002975 | 0.167456 |
| poisson_v3_1_pure | test | 0-0 | 0.075823 | 0.025930 | 0.387825 |
| poisson_v3_1_pure | test | 1-1 | 0.115672 | 0.042763 | 0.135291 |
| poisson_v3_1_pure | test | 2-1 | 0.077302 | 0.005828 | 0.099560 |
| poisson_v3_1_pure | test | 1-0 | 0.098733 | 0.016072 | 0.286391 |
| poisson_v3_1_pure | test | 0-1 | 0.093640 | 0.015031 | 0.282201 |

Full total-goals calibration bins and extreme-score sanity checks are stored in the adjacent CSV artifacts.
