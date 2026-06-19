# P1A.2 — backtest servido 1X2G

Modo `sample`, N=300, ejecutado mediante `MatchDistribution` con `historical_replay_asof`.

| Modelo servido | N | Accuracy | Balanced | Log Loss | Brier | RPS | ECE | Draw F1 | Goal RMSE | Scoreline LL |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| p1a2_shadow | 300 | 0.6300 | 0.5021 | 0.8652 | 0.5063 | 0.5056 | 0.0722 | 0.0000 | 1.3290 | 2.9240 |
| production_v4_1 | 300 | 0.5867 | 0.4961 | 0.8819 | 0.5147 | 0.5012 | 0.0528 | 0.1569 | nan | nan |

Historical replay correctly omits Poisson v3.1 scorelines because v3.1 has no temporal snapshot.

Este backtest no cambia ni invoca una selección pública del candidato; usa la entrada interna shadow del mismo pipeline.
