# Modelo v3 explicado

## Objetivo

v3 combina la fortaleza actual de FIFA con soporte historico y de calidad de
datos. Su diseno es conservador: FIFA domina porque es la senal actual mas
completa para selecciones 2026.

## Inputs

- `team_model_ratings_v2.csv`: base FIFA/historica previa.
- `fifa_mens_ranking_latest.csv` o manual: rank/puntos actuales.
- `team_elo_ratings.csv`: soporte historico cronologico.
- `team_historical_features.csv`: rendimiento historico.
- `team_enrichment_features.csv` opcional: cobertura xG/mercado para soporte.

## Normalizacion y joins

Los equipos se unen por nombres normalizados y aliases. El pipeline evita
suponer que `team_id` historico coincide con proveedores externos. Si un equipo
no tiene FIFA, queda en una rama fallback y su score no se infla con senales
faltantes.

## Formula principal

```text
fifa_component = minmax(FIFA points or inverse FIFA rank) on 0..100
historical_support = model_score_v2 if present else ranking_score
elo_support = elo_score_0_100
reliability_support = reliability_score scaled to 0..100

base_supporting =
  0.40 * elo_support
+ 0.35 * historical_support
+ 0.25 * reliability_support

if enrichment is available:
  supporting =
    0.65 * base_supporting
  + 0.15 * xg_support
  + 0.15 * market_support
  + 0.05 * coverage_support
else:
  supporting = base_supporting

model_score_v3 =
  0.95 * fifa_component
+ 0.05 * supporting
```

Si no hay FIFA:

```text
model_score_v3 = supporting * 0.55
```

## Guardrail de orden FIFA

El codigo protege el orden relativo de equipos rankeados por FIFA: un equipo con
peor FIFA rank no debe quedar artificialmente arriba por ruido de soporte. Esto
mantiene v3 como ranking actualista.

## Outputs

`team_model_ratings_v3.csv` incluye score v3, componentes, columnas historicas,
FIFA, Elo y banderas de cobertura. Es input para v3.1, ranking service, Poisson
y simuladores.

## Limitaciones

- No es una validacion temporal pura; usa snapshots actuales para forecast.
- El componente avanzado en v3 es pequeno.
- Equipos sin FIFA quedan penalizados por fallback.
- No modela lesiones, alineaciones confirmadas ni tactica de partido.
