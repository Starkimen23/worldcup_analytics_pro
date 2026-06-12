# WC2026 Model Technical Whitepaper

Generado: 2026-06-06 15:52:01 UTC

## 1. Proposito

Copa del Mundo 2026 by Draft Analytica estima probabilidades de partido, rankings y resultados
de torneo para el Mundial 2026 usando datos historicos, FIFA, Elo, xG, mercado,
Poisson y Monte Carlo.

## 2. Alcance

El sistema es probabilistico y documentalmente auditado. No garantiza resultados
ni sustituye informacion oficial de alineaciones/lesiones.

## 3. Fuentes

Historico Mundial CSV, FIFA/ranking local, StatsBomb Open Data, Transfermarkt
Open Data, configuracion local de grupos/bracket 2026 y diagnosticos propios.

## 4. Capas de datos

Raw/external -> processed -> canonical -> features -> ratings -> enrichment ->
diagnostics -> API/frontend.

## 5. Canonicalizacion

`src/canonical.py` produce facts y dims. `dim_teams` y aliases evitan depender
de IDs incompatibles entre proveedores.

## 6. Features historicas

`src/features.py` genera volumen, resultados, goles, tasas, etapas, podios y
penales por equipo.

## 7. Ratings internos

`src/ratings.py` combina ataque, defensa, experiencia, penales, exito y
fortaleza historica.

## 8. Reliability

`src/team_lineage.py` aplica shrinkage por partidos/torneos y excluye entidades
legacy no elegibles.

## 9. FIFA

`src/fifa_ranking.py` normaliza nombres, puntos/rank y construye score 0-100.

## 10. Elo

`src/elo_ratings.py` actualiza Elo cronologicamente desde partidos del Mundial.

## 11. Modelo v2

v2 = 0.90 FIFA + 0.07 historico + 0.03 reliability, con fallback historico si
no hay FIFA.

## 12. Modelo v3

v3 = 0.95 FIFA + 0.05 soporte. El soporte mezcla Elo, historico, reliability y,
si existe, enrichment pequeno.

## 13. Enrichment

StatsBomb aporta xG/eventos; Transfermarkt aporta mercado. `team_enrichment`
los alinea por equipo normalizado.

## 14. Modelo v3.1

v3.1 conserva v3 y aplica overlay xG/mercado solo cuando hay cobertura. Pesos
existentes: `{"base_v3_weight": 0.78, "xg_weight": 0.14, "market_weight": 0.08}`.

## 15. Poisson

Ratings y goles historicos se transforman en lambdas. La matriz independiente
Poisson produce scorelines y 1X2.

## 16. Score matrix

Matriz 0..max_goals normalizada. Suma clases de victoria, empate y derrota.

## 17. Simulador de partido

Muestrea scorelines/lambdas para estimar distribuciones empiricas de partido.

## 18. Simulador de torneo

Simula grupos, terceros, bracket y rondas KO; agrega probabilidades por etapa.

## 19. API

FastAPI expone prediccion, simulacion, rankings, grupos, data explorer y
reportes.

## 20. Frontend

Next/React consume endpoints via `lib/api.ts` y adapta respuestas en
`lib/adapters.ts`.

## 21. Explainability

Explica drivers, riesgos y cobertura con base en outputs reales de servicio.

## 22. Validacion

Backtests 1X2, baselines, segmentos, calibracion, draw audit, leakage audit y
score matrix validation.

## 23. Leakage

Snapshots actuales son validos para forecast WC2026 pero no para backtests
historicos leakage-free.

## 24. Draw calibration

Auditoria detecta problema de argmax de empates; no hay capa promovida.

## 25. Limitaciones

Cobertura parcial, snapshots actuales, independencia Poisson, bracket local
aproximado y ausencia de datos live.

## 26. Gobernanza

No cambiar pesos/configuracion productiva sin validacion temporal robusta y
documentacion de decision.

## 27. Checklist documental

Ver `data/processed/diagnostics/model_documentation_completion_checklist.csv`.

## 28. Roadmap v4

Features rolling, snapshots as-of, calibracion promocionable, datos live,
monitoreo post-partido y pruebas de regresion automatizadas.
