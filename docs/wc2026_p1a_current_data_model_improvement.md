# WC2026 P1A — mejora del modelo con data actual

**Fecha:** 18 de junio de 2026. **Estado:** implementación y backtest offline completos; ningún candidato fue promovido; v4.1 y Poisson v3.1 permanecen como defaults servidos.

## Qué data actual se exprimió

- 49,421 resultados internacionales con torneo, neutralidad y marcador.
- Elo dinámico reconstruido en P1A con estado prepartido y actualización por lotes de fecha.
- Forma histórica as-of con decay, ataque/defensa, descanso, fuerza de rival y tipo de competición.
- 67,894 snapshots FIFA históricos. El archivo tenía puntos pero no rank; se derivó rank dentro de cada fecha por orden de puntos, sin modificar v4.
- 3,904 tiros StatsBomb con xG y fecha. Se reconstruyeron agregados match-level previos al partido, con coverage explícita.
- Market value existente como contexto forecast-only. No se incorporó al backtest.

El store resultante está en `data/processed/v4_2/match_feature_store_p1a_asof.csv`: 49,421 filas, 119 columnas, rango 1872-11-30–2026-06-16. Los cutoffs de forma, FIFA y xG tienen cero casos `source_date >= match_date`.

## Scripts encontrados y decisión operativa

El inventario completo está en `docs/p1a_existing_data_and_scripts_audit.md`. Las rutas locales de resultados, FIFA, StatsBomb y Transfermarkt ya están conectadas o cacheadas. API-Football, football-data odds y los schemas de fixtures/lineups/injuries siguen incompletos o vacíos.

Conviene ejecutar ahora solo:

- `scripts/v4/build_p1a_feature_store.py`
- `scripts/v4/train_v4_2_p1a_model.py`
- `scripts/v4/train_p1a_goal_model.py`
- `scripts/v4/build_p1a_segmented_backtest.py`

Conviene usar en dry-run únicamente los builders/ingestas v4 existentes porque escriben rutas activas. No conviene ejecutar `update_v4_data_daily.py`, rebuilds v3/v3.1, ingestas API-Football ni refresh de enrichment durante P1A. StatsBomb y Transfermarkt necesitan dry-run y output versionado antes de un refresh real.

## Features P1A creadas

### Forma con decay

`weighted_points_last_5/10`, `weighted_goal_diff_last_5/10`, `recency_weighted_form`, `days_since_last_match` por lado.

### Ataque y defensa

GF/GA 5 y 10, `attack_form_last_10`, `defense_form_last_10`, clean-sheet rate y failed-to-score rate por lado.

### Ajuste por rival

Puntos y goal difference ajustados por Elo rival, resultado vs expectativa Elo y goles for/against vs expectativa Elo.

### Competición

Friendly, qualifier, major tournament, confederation tournament, `competition_weight`, forma competitiva y amistosa.

### FIFA as-of

Rank/points prepartido, diferencias, snapshot dates y missing flags. El join usa exclusivamente snapshots con `ranking_date < match_date`.

### xG match-level as-of

xG for/against/diff, shots for, cutoff, matches disponibles, source y coverage por lado. Solo se usan partidos StatsBomb estrictamente anteriores.

### Calidad y fallback

`has_elo`, `has_fifa`, `has_form`, `has_market`, `has_xg`, `data_quality_score`, `coverage_tier`, `fallback_reason`, cutoffs por fuente y `strictly_before_match_cutoff`.

## Features excluidas por leakage o falta de temporalidad

- Market total/median/top26: se conservan como snapshot forecast-only; `market_historical_training_eligible=false` para las 49,421 filas.
- `team_xg_features.csv`: agregado snapshot sin effective date; no se usa. Se vuelve al shot log match-level.
- FIFA latest: `fifa_last_updated` vacío; no se usa históricamente.
- Squads históricos: útiles para análisis, pero no representan la plantilla WC2026 ni una disponibilidad prepartido homogénea.
- Fixtures, lineups, injuries/suspensions y odds: cero filas normalizadas.
- Contexto de venue/clima/travel: scaffolds sin valores defendibles.

## Resultado 1X2: v4.1 vs v4.2 P1A

El candidato seleccionado por validation fue `plus_decay_form` (14 features). La comparación exacta contra las predicciones materializadas de v4.1 usa los mismos 7,709 partidos de validation y 8,124 de test.

| Split | Modelo | Accuracy | Balanced acc. | Log Loss | Brier | RPS | ECE | Draw F1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Validation | v4.1 materializado | 0.5671 | 0.5073 | 0.9183 | 0.5395 | 0.5019 | 0.0283 | 0.2621 |
| Validation | P1A decay | 0.5723 | 0.5140 | 0.9144 | 0.5383 | 0.5036 | 0.0330 | 0.2749 |
| Test | v4.1 materializado | 0.5905 | 0.5202 | 0.8806 | 0.5169 | 0.4845 | 0.0196 | 0.2271 |
| Test | P1A decay | 0.5891 | 0.5199 | 0.8816 | 0.5182 | 0.4881 | 0.0339 | 0.2266 |

Lectura: decay mejora Log Loss/Brier, accuracy, balanced accuracy y Draw F1 en validation, pero empeora ECE. En test es peor que el v4.1 materializado en todas las métricas principales. Contra una reestimación v4.1-equivalente sobre el store P1A sí mejora ligeramente Log Loss/Brier, pero no ECE test. No cumple promoción.

Las ablations más amplias recuperan empates (Draw F1 test hasta 0.3128 con FIFA), pero empeoran Log Loss/Brier/ECE. Esto no es una mejora global calibrada.

## Resultado del modelo de goles

Se entrenó una regresión Poisson independiente para goles home/away con Elo prepartido, ataque/defensa, descanso, neutralidad y competición. No se implementó Dixon–Coles: primero se exigió validar el baseline entrenado mínimo.

Comparación común contra Poisson v3.1 actual:

| Split | Modelo | N | Goal log-lik./match | RMSE | MAE | Log Loss 1X2 | Brier 1X2 | O2.5 Brier |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Validation | goal_model_p1a | 6,848 | -2.8282 | 1.2149 | 0.9278 | 0.9059 | 0.5348 | 0.2442 |
| Validation | Poisson v3.1 snapshot | 6,848 | -3.0511 | 1.3414 | 0.9976 | 1.0113 | 0.6007 | 0.2514 |
| Test | goal_model_p1a | 7,304 | -2.8411 | 1.2517 | 0.9526 | 0.8780 | 0.5173 | 0.2501 |
| Test | Poisson v3.1 snapshot | 7,304 | -3.0471 | 1.3670 | 1.0028 | 0.9749 | 0.5769 | 0.2518 |

El candidato gana los ocho checks definidos en validation/test. Sin embargo, Poisson v3.1 usa ratings actuales y su fila histórica no es leakage-safe; la magnitud no debe interpretarse como edge ex ante definitivo. El artefacto queda en `models/p1a/goal_model_p1a.json`, offline y no default.

## Backtest segmentado

La forma con decay mejora sobre todo en partidos neutrales (N=2,622; Δ Log Loss -0.0024, Δ Brier -0.0017, Δ ECE -0.0035) y en la era 2023-2026 reduce Log Loss -0.0025. En 2018-2022 la mejora de Log Loss es casi nula (-0.0001) y ECE empeora +0.0032. En coverage strong y limited el Log Loss cambia -0.0012 y -0.0009, respectivamente: no aparece una brecha enorme, pero tampoco evidencia suficiente para descartar sesgo.

Hay segmentos de confederación con menos de 100 partidos que no permiten conclusiones. Con N suficiente, AFC-vs-AFC mejora las tres métricas probabilísticas; UEFA-vs-UEFA empeora Log Loss/Brier aunque mejora ECE. La ganancia no es estable globalmente. Ver `reports/p1a/p1a_segmented_backtest.md` y el CSV completo versionado.

## Qué quedó como candidato

- `v4_2_p1a_weighted_softmax_candidate`: ablation decay, offline, `default=false`, no promotable.
- `goal_model_p1a_independent_poisson_v1`: supera el benchmark v3.1 snapshot, offline, `default=false`.
- Feature set `p1a_asof_v1`: usable para investigación y siguiente ronda.

No se modificaron `SUPPORTED_V4_MODEL_VERSIONS`, `V4_MODEL_VERSION`, MatchDistribution ni el frontend. Esta omisión es intencional: Fase 5 exigía integración solo si los modelos P1A pasaban; el gate 1X2 no pasó.

## Qué no se pudo mejorar con la data actual

- FIFA termina en 2024-09-19 y no representa el ranking efectivo 2025-2026.
- xG cubre solo ~30/48 WC2026 y termina en 2022 para el dataset abierto disponible.
- No hay xG/xGA reciente 48/48, npxG, shots/SOT against, posesión ni corners homogéneos.
- No existen convocatorias WC2026 efectivas, player availability, minutos ni club strength as-of.
- No existen lineups, bajas ni odds normalizados.
- No hay fixture oficial normalizado con kickoff/venue para contextualizar rest/travel/weather.
- El histórico carece de kickoff time; batching por fecha evita leakage, pero pierde orden real de esos 140 grupos equipo-fecha.

## Data externa recomendada para P1B/P1C

Prioridad sugerida:

1. Fixtures oficiales con kickoff, venue e IDs estables.
2. xG/xGA 48/48 con shots y SOT for/against, fecha y source version.
3. Rosters WC2026 y player minutes/club strength con effective/retrieved timestamps.
4. Injuries/suspensions y lineups con disponibilidad observada pre-kickoff.
5. Odds opening/closing para benchmark externo; closing no debe entrar como feature si el objetivo es independencia pre-market.
6. Posesión, corners y otras stats solo después de resolver cobertura/cutoffs de los bloques anteriores.

## Recomendación final

Mantener v4.1 y Poisson v3.1 como defaults por ahora. Conservar goal_model_p1a como candidato prioritario para shadow/replay cuando exista un benchmark temporal limpio. Para 1X2, la siguiente iteración debe centrarse en actualización FIFA/xG y calibración por era/segmento, no en añadir más features snapshot ni modelos más complejos.
