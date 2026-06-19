# P1A — backtest segmentado

Comparación en test común (`>=2018`) entre `plus_decay_form` y `baseline_v4_1_features`. Deltas negativos de Log Loss/Brier/ECE favorecen al candidato. Segmentos con menos de 100 partidos se muestran en el CSV, pero no se usan para conclusiones fuertes.

## Dónde mejora más

| Dimensión | Segmento | N | Δ Log Loss | Δ Brier | Δ ECE | Δ Accuracy | Δ Draw F1 | Veredicto |
|---|---|---:|---:|---:|---:|---:|---:|---|
| confederation_pair | AFC vs AFC | 107 | -0.0106 | -0.0068 | -0.0018 | -0.0280 | -0.0197 | improves_all |
| match_type | other | 1199 | -0.0045 | -0.0029 | -0.0004 | +0.0008 | +0.0075 | improves_all |
| away_confederation | CAF | 407 | -0.0029 | -0.0015 | +0.0001 | +0.0049 | +0.0188 | mixed |
| away_confederation | AFC | 407 | -0.0025 | -0.0021 | +0.0156 | -0.0074 | -0.0044 | mixed |
| era | 2023-2026 | 3614 | -0.0025 | -0.0015 | +0.0022 | +0.0000 | +0.0033 | mixed |
| neutrality | neutral | 2622 | -0.0024 | -0.0017 | -0.0035 | -0.0034 | +0.0086 | improves_all |
| confederation_pair | UEFA vs not_in_wc2026_48 | 813 | -0.0023 | -0.0012 | -0.0008 | -0.0025 | -0.0160 | improves_all |
| away_confederation | CONMEBOL | 285 | -0.0019 | -0.0010 | +0.0113 | -0.0105 | -0.0191 | mixed |

## Dónde empeora más

| Dimensión | Segmento | N | Δ Log Loss | Δ Brier | Δ ECE | Δ Accuracy | Δ Draw F1 | Veredicto |
|---|---|---:|---:|---:|---:|---:|---:|---|
| confederation_pair | UEFA vs UEFA | 212 | +0.0036 | +0.0016 | -0.0012 | +0.0142 | +0.0480 | mixed |
| away_confederation | CONCACAF | 263 | +0.0027 | +0.0015 | +0.0056 | +0.0000 | +0.0203 | worsens_all |
| confederation_pair | CONMEBOL vs not_in_wc2026_48 | 225 | +0.0009 | +0.0012 | -0.0102 | -0.0133 | -0.0646 | mixed |
| match_type | major_tournament | 493 | +0.0007 | -0.0004 | +0.0030 | -0.0020 | +0.0121 | mixed |
| confederation_pair | AFC vs not_in_wc2026_48 | 568 | +0.0005 | -0.0004 | +0.0105 | -0.0018 | +0.0071 | mixed |
| home_confederation | CAF | 490 | +0.0004 | +0.0003 | -0.0044 | -0.0041 | -0.0039 | mixed |
| confederation_pair | CONCACAF vs not_in_wc2026_48 | 331 | +0.0003 | -0.0001 | +0.0016 | +0.0030 | -0.0039 | mixed |
| home_confederation | CONMEBOL | 285 | +0.0003 | -0.0002 | -0.0030 | -0.0105 | -0.0026 | mixed |

## Lectura de estabilidad y sesgo

- Era 2018-2022: Δ Log Loss -0.0001, Δ Brier -0.0001, Δ ECE +0.0032 (N=4510).
- Era 2023-2026: Δ Log Loss -0.0025, Δ Brier -0.0015, Δ ECE +0.0022 (N=3614).
- Coverage strong: Δ Log Loss -0.0012; coverage limited: -0.0009. La diferencia entre tiers se trata como señal de riesgo de sesgo, no como causalidad.
- Los segmentos xG/market describen cobertura; market no fue feature del modelo histórico y por tanto no puede causar directamente la mejora.
- El candidato decay no mejora ECE global en test. La ganancia no es estable en las tres métricas probabilísticas, por lo que v4.1 debe mantenerse como default.
- Confederación solo se asigna con el mapping de las 48 selecciones WC2026; partidos de otras selecciones quedan como `not_in_wc2026_48`.

## Conclusión

La forma con decay produce una mejora pequeña y repetible en Log Loss/Brier global, pero no una mejora calibrada universal. Es útil como candidato de investigación y para diseño de una siguiente ronda; no cumple el estándar de promoción P1A.
