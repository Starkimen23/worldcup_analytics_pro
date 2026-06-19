# WC2026 P1A.3 — calibración de empates

## Resultado

P1A.3 queda en `SHADOW_ONLY`. No cambia defaults, flags, endpoints ni usuarios activos.

La alternativa seleccionada únicamente con validation fue un blend restringido de 95% v4.1 y 5% del modelo de goles `poisson_calibrated_v3`. En test conserva Draw F1, recall, Log Loss y Brier dentro de los gates, pero ECE es 0.021619 frente al máximo permitido de 0.021516. Por esa diferencia de 0.000103 no se promueve.

La recomendación operativa es:

- v4.1 para probabilidades 1X2;
- `poisson_calibrated_v3` como candidato de scorelines en shadow;
- producción continúa con v4.1 + Poisson v3.1 hasta una promoción posterior explícita.

## Diagnóstico

El colapso no proviene de una probabilidad media de empate cercana a cero. El problema es el ranking de clase: el Poisson calibrado asigna masa a 0-0, 1-1 y 2-2, pero casi nunca hace que `draw` sea el argmax de 1X2. Al darle 60% de peso en P1A.2, Draw F1 cayó de 0.227121 a 0.019598 en test.

P1A.3 materializa el diagnóstico completo en [draw_failure_diagnostics.md](../reports/p1a_3/draw_failure_diagnostics.md), con conteos reales, matrices de confusión, bins de P(draw), desacuerdos y segmentos por importancia, neutralidad, fuerza del favorito y diferencia Elo.

## Protocolo sin leakage

Las familias evaluadas fueron:

- sesgo aditivo al logit de empate;
- temperatura específica para empate;
- piso dinámico según cercanía Elo;
- boost de scorelines 0-0, 1-1, 2-2 y 3-3;
- corrección Dixon-Coles;
- blend v4.1/goal con restricciones de empate.

Hiperparámetros y familia ganadora se eligieron sólo en validation. Un candidato factible debe conservar al menos 90% del Draw F1 y 85% del recall de v4.1, acercar P(draw) a la tasa observada y dejar una brecha absoluta no mayor a 0.07. Dentro de ese conjunto se maximiza Draw F1; LL, Brier y ECE son desempates. Test se consulta una sola vez para promotion gates.

## Comparación principal

| Variante | Split | Log Loss | Brier | ECE | Draw recall | Draw F1 | P(draw) |
|---|---|---:|---:|---:|---:|---:|---:|
| v4.1 | validation | 0.918258 | 0.539524 | 0.028276 | 0.229444 | 0.262139 | 0.303983 |
| P1A.2 blend | validation | 0.902493 | 0.531767 | 0.024766 | 0.020000 | 0.037895 | 0.261149 |
| blend 95/5 | validation | 0.915488 | 0.538293 | 0.026117 | 0.215556 | 0.253678 | 0.300416 |
| v4.1 | test | 0.880570 | 0.516939 | 0.019560 | 0.181119 | 0.227121 | 0.288899 |
| P1A.2 blend | test | 0.871506 | 0.512442 | 0.019936 | 0.010106 | 0.019598 | 0.248242 |
| blend 95/5 | test | 0.878494 | 0.516027 | 0.021619 | 0.158764 | 0.206729 | 0.285508 |

Goal LL y Goal RMSE no cambian entre calibradores 1X2 porque P1A.3 no reentrena lambdas ni altera el scoreline servido. Los valores y todas las familias están en [draw_calibration_comparison.md](../reports/p1a_3/draw_calibration_comparison.md).

## Gates y decisión

El candidato pasa:

- Draw F1 en test dentro de 10% de v4.1;
- recall de empate dentro de 15%;
- Log Loss no peor;
- Brier no peor;
- estabilidad de LL y Brier en validation y test.

Falla el gate ECE dentro de 10%. La decisión auditable está en [promotion_decision_draw_calibrated.md](../reports/p1a_3/promotion_decision_draw_calibrated.md).

## Reproducción

```powershell
.\.venv\Scripts\python.exe scripts\v4\train_p1a_3_draw_calibration.py --dry-run
.\.venv\Scripts\python.exe scripts\v4\train_p1a_3_draw_calibration.py
.\.venv\Scripts\python.exe -m pytest tests\test_p1a_3_draw_calibration.py -q
```

El artefacto [draw_calibration_candidates.json](../models/p1a_3/draw_calibration_candidates.json) conserva `default: false` y registra que el fit fue `validation_only` y test se usó sólo para gates.
