# Inventario de datos WC2026

Generado: 2026-06-06 15:52:01 UTC

Este reporte audita los archivos bajo `data/` que pueden alimentar modelo,
aplicacion, auditoria, simulaciones, reportes o documentacion. El detalle
exhaustivo por archivo esta en `data/processed/diagnostics/full_data_inventory.csv` con 521
filas. Este Markdown resume la estructura y deja un apendice de rutas para
trazabilidad.

Por el limite explicito de no tocar auth/billing, el inventario excluye archivos
de soporte con patrones `beta_users`, `supabase`, `stripe` o `billing`. No se
leyeron secretos ni `.env`.

## Cobertura por capa

| capa | archivos |
| --- | --- |
| external | 313 |
| processed | 27 |
| processed/canonical | 8 |
| processed/diagnostics | 60 |
| processed/enrichment | 8 |
| processed/features | 1 |
| processed/ratings | 7 |
| raw | 54 |
| reports | 40 |
| scenarios | 3 |

## Cobertura por tipo de fuente

| tipo | archivos |
| --- | --- |
| Elo | 1 |
| FIFA/ranking | 7 |
| configuracion | 2 |
| diagnosticos | 61 |
| equipos | 16 |
| jugadores | 30 |
| market value | 3 |
| otro | 56 |
| partidos | 19 |
| torneo/grupo | 16 |
| xG | 310 |

## Datasets principales

| ruta | tipo | filas | columnas | granularidad | rango temporal | equipos | nulos pct | uso |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| data/external/fifa/fifa_mens_ranking_latest.csv | FIFA/ranking | 211 | 7 | equipo |  | 211; sample=Afghanistan, Albania, Algeria, American Samoa, Andorra, Angola | 28.57 | modelo, configuracion WC2026, grupos/bracket, frontend |
| data/processed/canonical/dim_teams.csv | equipos | 85 | 8 | equipo |  | 255; sample=Algeria, Angola, Argentina, Australia, Austria, Belgium | 0.00 | features, ratings, backtests, data explorer |
| data/processed/canonical/fact_matches.csv | partidos | 964 | 24 | partido | 1930-07-13 to 2022-12-18 | 170; sample=Algeria, Angola, Argentina, Australia, Austria, Belgium | 2.64 | features, ratings, backtests, data explorer |
| data/processed/diagnostics/calibration_report.md | diagnosticos |  | 0 | diagnostico |  |  |  | auditoria, validacion, documentacion |
| data/processed/diagnostics/draw_reliability_report.md | diagnosticos |  | 0 | diagnostico |  |  |  | auditoria, validacion, documentacion |
| data/processed/diagnostics/model_baseline_comparison.csv | diagnosticos | 9 | 14 | diagnostico |  |  | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/model_v31_backtest_summary.json | diagnosticos | 1 | 4 | diagnostico |  |  |  | auditoria, validacion, documentacion |
| data/processed/enrichment/player_market_value.csv | market value | 27987 | 7 | jugador | 2005-12-02 to 2026-02-27 | 1093; sample=1. FC Slovácko, 1. Fußball- und Sportverein Mainz 05, 1. Fußball-Club Köln, 1. Fußballclub Heidenheim 1846, 1. Fußballclub Union Berlin, 1.FC Heidenheim 1846 | 0.00 | enrichment, data explorer, explainability, frontend |
| data/processed/enrichment/team_market_value_features.csv | market value | 118 | 8 | equipo |  | 118; sample=Albania, Algeria, Andorra, Argentina, Armenia, Australia | 0.00 | enrichment, data explorer, explainability, frontend |
| data/processed/enrichment/official_squads_statsbomb.csv | xG | 6966 | 20 | jugador | 1958-06-24 to 2022-12-18 | 44; sample=Argentina, Australia, Belgium, Brazil, Cameroon, Canada | 10.39 | enrichment, data explorer, explainability, frontend |
| data/processed/enrichment/player_advanced_stats.csv | xG | 1387 | 14 | jugador |  | 44; sample=Argentina, Australia, Belgium, Brazil, Cameroon, Canada | 0.00 | enrichment, data explorer, explainability, frontend |
| data/processed/enrichment/player_xg_features.csv | xG | 890 | 9 | jugador |  | 44; sample=Argentina, Australia, Belgium, Brazil, Cameroon, Canada | 0.00 | enrichment, data explorer, explainability, frontend |
| data/processed/enrichment/statsbomb_shots_xg.csv | xG | 3904 | 22 | tiro | 1958-06-24 to 2022-12-18 | 44; sample=Argentina, Australia, Belgium, Brazil, Cameroon, Canada | 0.00 | enrichment, data explorer, explainability, frontend |
| data/processed/enrichment/team_enrichment_features.csv | xG | 221 | 22 | equipo | 2026-06-04 to 2026-06-04 | 221; sample=Afghanistan, Albania, Algeria, American Samoa, Andorra, Angola | 50.64 | modelo, rankings, API, frontend |
| data/processed/enrichment/team_xg_features.csv | xG | 44 | 8 | equipo |  | 44; sample=Argentina, Australia, Belgium, Brazil, Cameroon, Canada | 0.00 | documentacion o soporte |
| data/processed/ratings/team_elo_ratings.csv | Elo | 88 | 7 | equipo | 1938 to 2022 | 88; sample=Algeria, Angola, Argentina, Australia, Austria, Belgium | 0.00 | modelo, rankings, API, frontend |
| data/processed/ratings/team_internal_ratings.csv | equipos | 85 | 12 | equipo |  | 170; sample=Algeria, Angola, Argentina, Australia, Austria, Belgium | 0.00 | modelo, rankings, API, frontend |
| data/processed/ratings/team_model_ratings_v2.csv | equipos | 80 | 41 | equipo | 1930 to 2022 | 88; sample=Algeria, Angola, Argentina, Australia, Austria, Belgium | 8.05 | modelo, rankings, API, frontend |
| data/processed/ratings/team_model_ratings_v3.csv | equipos | 221 | 29 | equipo |  | 227; sample=Afghanistan, Albania, Algeria, American Samoa, Andorra, Angola | 31.83 | modelo, rankings, API, frontend |
| data/processed/ratings/team_model_ratings_v31.csv | xG | 221 | 49 | equipo |  | 227; sample=Afghanistan, Albania, Algeria, American Samoa, Andorra, Angola | 38.45 | modelo, rankings, API, frontend |

## Como leer el CSV de inventario

Cada fila del CSV incluye ruta exacta, nombre, extension, capa, fuente original,
tipo de fuente, filas, columnas, descripciones de columnas importantes,
granularidad, rango temporal, cobertura de equipos/jugadores/torneos/anos,
porcentaje global de nulos, campos de join, riesgos de calidad, area de uso,
limitaciones conocidas, tamano de archivo y fecha de modificacion.

La columna `important_column_descriptions` no pretende sustituir un diccionario
de datos completo para cada proveedor externo. Identifica las columnas que
afectan joins, features, ratings, probabilidades, validacion y visualizacion.

## Riesgos transversales

- Los historicos del Mundial tienen nombres de equipos, IDs y entidades
  heredadas; por eso la normalizacion de selecciones es parte central del
  pipeline.
- FIFA, mercado y algunas capas de xG son snapshots actuales o cobertura
  incompleta. Son validos para forecast WC2026, pero contaminan backtests
  historicos si se usan sin cortes temporales.
- Los diagnosticos de calibracion, draw y backtesting pueden tener alcances
  distintos. Sus metricas solo deben compararse cuando el reporte indique el
  mismo universo de partidos/folds.
- `official_squads_statsbomb.csv` describe lineups/plantillas historicas de
  partidos StatsBomb, no convocatorias oficiales 2026.

## Apendice: archivos auditados

| ruta | tipo | filas | cols | granularidad | temporal | equipos | nulos | uso |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| data/external/fifa/fifa_mens_ranking_latest.csv | FIFA/ranking | 211 | 7 | equipo |  | 211; sample=Afghanistan, Albania, Algeria, American Samoa, Andorra, Angola | 28.57 | modelo, configuracion WC2026, grupos/bracket, frontend |
| data/external/fifa/fifa_mens_ranking_manual.csv | FIFA/ranking | 211 | 6 | equipo |  | 211; sample=Afghanistan, Albania, Algeria, American Samoa, Andorra, Angola | 33.33 | modelo, configuracion WC2026, grupos/bracket, frontend |
| data/external/fifa/team_name_aliases.csv | FIFA/ranking | 16 | 3 | equipo |  |  | 0.00 | modelo, configuracion WC2026, grupos/bracket, frontend |
| data/external/fifa/world_cup_2026_bracket_slots.csv | configuracion | 31 | 8 | partido |  |  | 0.40 | modelo, configuracion WC2026, grupos/bracket, frontend |
| data/external/fifa/world_cup_2026_groups_official.csv | configuracion | 48 | 8 | equipo |  | 48; sample=Algeria, Argentina, Australia, Austria, Belgium, Bosnia and Herzegovina | 0.00 | modelo, configuracion WC2026, grupos/bracket, frontend |
| data/external/team_form/team_form_manual.csv | equipos | 8 | 6 | equipo |  | 8; sample=Argentina, Brazil, England, France, Germany, Netherlands | 83.33 | documentacion o soporte |
| data/external/transfermarkt/national_teams.csv | equipos | 118 | 17 | equipo |  | 354; sample=10521, 10533, 11953, 13342, 13497, 13941 | 6.33 | documentacion o soporte |
| data/external/transfermarkt/clubs.csv | jugadores | 796 | 17 | archivo |  | 23; sample=0, 1, 10, 11, 12, 13 | 11.81 | documentacion o soporte |
| data/external/transfermarkt/players.csv | jugadores | 47701 | 26 | jugador | 1968-07-31 to 2035-06-30 | 105; sample=10521.0, 10533.0, 11953.0, 13342.0, 13497.0, 13941.0 | 16.41 | documentacion o soporte |
| data/external/transfermarkt/player_valuations.csv | market value | 507815 | 6 | jugador | 2000-01-20 to 2026-02-27 |  | 0.74 | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/competitions.json | xG | 80 | 12 | archivo | 1958 to 2026 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3750180.json | xG | 2920 | 31 | evento | 2010 to 2055 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3750191.json | xG | 2748 | 33 | evento | 1953 to 2079 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3793185.json | xG | 3140 | 33 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857254.json | xG | 3680 | 34 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857255.json | xG | 4450 | 32 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857256.json | xG | 3210 | 32 | evento | 1952 to 1952 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857257.json | xG | 3594 | 35 | evento | 2061 to 2061 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857258.json | xG | 3656 | 30 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857259.json | xG | 3270 | 34 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857260.json | xG | 2912 | 31 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857261.json | xG | 3315 | 32 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857262.json | xG | 3378 | 31 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857263.json | xG | 3603 | 34 | evento | 2068 to 2068 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857264.json | xG | 4052 | 34 | evento | 2083 to 2083 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857265.json | xG | 3184 | 33 | evento | 2074 to 2074 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857266.json | xG | 3853 | 28 | evento | 1947 to 2027 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857267.json | xG | 2827 | 32 | evento | 1909 to 2071 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857268.json | xG | 3499 | 35 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857269.json | xG | 3786 | 32 | evento | 1969 to 1969 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857270.json | xG | 3441 | 32 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857271.json | xG | 3649 | 32 | evento | 2006 to 2006 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857272.json | xG | 3519 | 31 | evento | 2036 to 2036 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857273.json | xG | 3133 | 33 | evento | 1944 to 1999 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857274.json | xG | 3563 | 30 | evento | 1928 to 2036 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857275.json | xG | 3564 | 32 | evento | 1949 to 1949 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857276.json | xG | 3388 | 33 | evento | 1916 to 1916 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857277.json | xG | 3719 | 31 | evento | 1905 to 2071 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857278.json | xG | 3596 | 31 | evento | 1986 to 2032 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857279.json | xG | 3963 | 33 | evento | 2075 to 2075 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857280.json | xG | 3299 | 32 | evento | 1905 to 1905 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857281.json | xG | 3724 | 34 | evento | 2062 to 2062 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857282.json | xG | 3687 | 33 | evento | 2046 to 2046 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857283.json | xG | 3620 | 31 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857284.json | xG | 3717 | 29 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857285.json | xG | 3133 | 31 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857286.json | xG | 3299 | 33 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857287.json | xG | 3462 | 31 | evento | 1947 to 2053 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857288.json | xG | 3359 | 33 | evento | 1929 to 1929 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857289.json | xG | 3375 | 33 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857290.json | xG | 3601 | 32 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857291.json | xG | 4351 | 30 | evento | 1971 to 1971 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857292.json | xG | 3869 | 31 | evento | 2088 to 2088 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857293.json | xG | 3495 | 31 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857294.json | xG | 4311 | 34 | evento | 1912 to 2025 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857295.json | xG | 3825 | 32 | evento | 1949 to 2068 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857296.json | xG | 4116 | 32 | evento | 2088 to 2088 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857297.json | xG | 3202 | 33 | evento | 2081 to 2081 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857298.json | xG | 3738 | 31 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857299.json | xG | 3346 | 32 | evento | 2001 to 2001 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857300.json | xG | 3329 | 33 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3857301.json | xG | 3546 | 33 | evento | 2018 to 2018 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3869117.json | xG | 3582 | 32 | evento | 2021 to 2021 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3869118.json | xG | 3505 | 30 | evento | 1907 to 1907 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3869151.json | xG | 4150 | 29 | evento | 1999 to 1999 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3869152.json | xG | 3618 | 33 | evento | 1919 to 1919 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3869219.json | xG | 4559 | 33 | evento | 1906 to 1906 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3869220.json | xG | 4750 | 30 | evento | 1927 to 1927 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3869253.json | xG | 4046 | 34 | evento | 1902 to 2080 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3869254.json | xG | 3422 | 34 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3869321.json | xG | 4708 | 33 | evento | 1928 to 1954 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3869354.json | xG | 3239 | 31 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3869420.json | xG | 5145 | 33 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3869486.json | xG | 3381 | 34 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3869519.json | xG | 3806 | 31 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3869552.json | xG | 3551 | 31 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3869684.json | xG | 3560 | 31 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3869685.json | xG | 4407 | 34 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3888699.json | xG | 3485 | 33 | evento | 2063 to 2063 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3888700.json | xG | 3602 | 33 | evento | 1923 to 2005 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3888701.json | xG | 3219 | 32 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3888702.json | xG | 2832 | 33 | evento | 1995 to 2062 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3888704.json | xG | 3697 | 33 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3888705.json | xG | 3644 | 32 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3888716.json | xG | 3063 | 35 | evento | 1948 to 2034 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3888717.json | xG | 3514 | 32 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3888718.json | xG | 3329 | 34 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3888719.json | xG | 3255 | 34 | evento | 1997 to 1997 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3888720.json | xG | 3178 | 34 | evento | 1941 to 1941 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3888854.json | xG | 3754 | 31 | evento | 1910 to 2012 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3889148.json | xG | 3054 | 34 | evento | 2044 to 2044 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3889149.json | xG | 2669 | 32 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3889217.json | xG | 3363 | 31 | evento | 1985 to 2039 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/3889218.json | xG | 3529 | 33 | evento | 2014 to 2014 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7525.json | xG | 3318 | 31 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7529.json | xG | 3320 | 29 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7530.json | xG | 3472 | 29 | evento | 2041 to 2041 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7531.json | xG | 3599 | 29 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7532.json | xG | 3097 | 32 | evento | 1959 to 2044 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7533.json | xG | 4010 | 30 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7534.json | xG | 3704 | 29 | evento | 2014 to 2014 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7535.json | xG | 3183 | 31 | evento | 1926 to 2016 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7536.json | xG | 3662 | 27 | evento | 1952 to 1952 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7537.json | xG | 3548 | 30 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7538.json | xG | 3117 | 30 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7539.json | xG | 3457 | 29 | evento | 1925 to 1925 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7540.json | xG | 3348 | 30 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7541.json | xG | 3869 | 29 | evento | 1955 to 1955 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7542.json | xG | 3243 | 30 | evento | 1981 to 1981 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7543.json | xG | 3822 | 30 | evento | 2000 to 2064 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7544.json | xG | 3952 | 27 | evento | 1980 to 2021 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7545.json | xG | 3463 | 32 | evento | 2052 to 2052 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7546.json | xG | 3742 | 28 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7547.json | xG | 3576 | 28 | evento | 2048 to 2048 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7548.json | xG | 3721 | 31 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7549.json | xG | 3219 | 30 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7550.json | xG | 3475 | 32 | evento | 1997 to 1997 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7551.json | xG | 3460 | 26 | evento | 2042 to 2096 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7552.json | xG | 3483 | 30 | evento | 1927 to 2067 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7553.json | xG | 3287 | 31 | evento | 2026 to 2026 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7554.json | xG | 3573 | 31 | evento | 2070 to 2099 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7555.json | xG | 3749 | 29 | evento | 1923 to 2034 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7556.json | xG | 3039 | 29 | evento | 1954 to 1985 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7557.json | xG | 3188 | 30 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7558.json | xG | 3268 | 29 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7559.json | xG | 3831 | 29 | evento | 1988 to 1988 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7560.json | xG | 3599 | 30 | evento | 1922 to 1952 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7561.json | xG | 3325 | 30 | evento | 1948 to 2088 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7562.json | xG | 3630 | 27 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7563.json | xG | 3605 | 30 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7564.json | xG | 3503 | 30 | evento | 1970 to 1970 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7565.json | xG | 4083 | 30 | evento | 1926 to 1926 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7566.json | xG | 2831 | 31 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7567.json | xG | 3708 | 30 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7568.json | xG | 3347 | 30 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7569.json | xG | 3410 | 29 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7570.json | xG | 3986 | 29 | evento | 1931 to 2048 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7571.json | xG | 2816 | 31 | evento | 1979 to 2082 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7572.json | xG | 3671 | 28 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7576.json | xG | 4153 | 29 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7577.json | xG | 2875 | 30 | evento | 1930 to 2085 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7578.json | xG | 3758 | 29 | evento | 1995 to 2083 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7579.json | xG | 3196 | 32 | evento | 2045 to 2045 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7580.json | xG | 3549 | 30 | evento | 1973 to 1973 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7581.json | xG | 4285 | 29 | evento | 1903 to 1903 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7582.json | xG | 5024 | 29 | evento | 1928 to 2087 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7583.json | xG | 3393 | 30 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7584.json | xG | 3715 | 30 | evento | 1997 to 2049 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7585.json | xG | 4019 | 32 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/7586.json | xG | 3318 | 30 | evento | 2060 to 2060 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/8649.json | xG | 3375 | 31 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/8650.json | xG | 3589 | 27 | evento | 1939 to 1963 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/8651.json | xG | 3303 | 30 | evento | 2021 to 2021 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/8652.json | xG | 4041 | 29 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/8655.json | xG | 3354 | 27 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/8656.json | xG | 4165 | 30 | evento |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/8657.json | xG | 4426 | 29 | evento | 2011 to 2011 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/events/8658.json | xG | 2978 | 29 | evento | 1944 to 1944 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3750180.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3750191.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3793185.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857254.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857255.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857256.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857257.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857258.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857259.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857260.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857261.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857262.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857263.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857264.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857265.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857266.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857267.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857268.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857269.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857270.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857271.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857272.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857273.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857274.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857275.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857276.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857277.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857278.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857279.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857280.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857281.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857282.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857283.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857284.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857285.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857286.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857287.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857288.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857289.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857290.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857291.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857292.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857293.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857294.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857295.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857296.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857297.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857298.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857299.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857300.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3857301.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3869117.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3869118.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3869151.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3869152.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3869219.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3869220.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3869253.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3869254.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3869321.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3869354.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3869420.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3869486.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3869519.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3869552.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3869684.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3869685.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3888699.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3888700.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3888701.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3888702.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3888704.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3888705.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3888716.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3888717.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3888718.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3888719.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3888720.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3888854.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3889148.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3889149.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3889217.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/3889218.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7525.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7529.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7530.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7531.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7532.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7533.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7534.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7535.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7536.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7537.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7538.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7539.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7540.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7541.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7542.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7543.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7544.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7545.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7546.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7547.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7548.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7549.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7550.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7551.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7552.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7553.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7554.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7555.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7556.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7557.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7558.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7559.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7560.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7561.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7562.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7563.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7564.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7565.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7566.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7567.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7568.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7569.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7570.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7571.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7572.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7576.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7577.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7578.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7579.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7580.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7581.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7582.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7583.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7584.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7585.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/7586.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/8649.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/8650.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/8651.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/8652.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/8655.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/8656.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/8657.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/lineups/8658.json | xG | 2 | 3 | equipo |  |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/matches/43/106.json | xG | 64 | 18 | partido | 1931 to 2026 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/matches/43/269.json | xG | 2 | 18 | partido | 1907 to 2026 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/matches/43/270.json | xG | 1 | 17 | partido | 1962 to 2026 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/matches/43/272.json | xG | 6 | 18 | partido | 1920 to 2026 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/matches/43/3.json | xG | 64 | 18 | partido | 1947 to 2026 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/matches/43/51.json | xG | 6 | 18 | partido | 1915 to 2026 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/matches/43/54.json | xG | 3 | 18 | partido | 1900 to 2026 |  |  | enrichment, data explorer, explainability, frontend |
| data/external/statsbomb/matches/43/55.json | xG | 1 | 18 | partido | 1938 to 2023 |  |  | enrichment, data explorer, explainability, frontend |
| data/processed/qualified_teams.csv | equipos | 625 | 8 | equipo |  | 263; sample=AGO, ARE, ARG, AUS, AUT, Algeria | 0.00 | documentacion o soporte |
| data/processed/teams.csv | equipos | 88 | 14 | equipo |  | 385; sample=0, 1, AGO, ARE, ARG, AUS | 4.46 | documentacion o soporte |
| data/processed/award_winners.csv | jugadores | 200 | 12 | equipo |  | 104; sample=ARG, AUS, AUT, Argentina, Australia, Austria | 1.17 | documentacion o soporte |
| data/processed/bookings.csv | jugadores | 3178 | 26 | partido | 1970-05-31 to 2022-12-18 | 259; sample=0, 1, AGO, ARE, ARG, AUS | 1.28 | documentacion o soporte |
| data/processed/goals.csv | jugadores | 3637 | 27 | partido | 1930-07-13 to 2022-12-18 | 259; sample=0, 1, AGO, ARE, ARG, AUS | 1.41 | documentacion o soporte |
| data/processed/penalty_kicks.csv | jugadores | 396 | 19 | partido | 1982-07-08 to 2022-12-18 | 109; sample=0, 1, ARG, AUS, Argentina, Australia | 5.77 | documentacion o soporte |
| data/processed/player_appearances.csv | jugadores | 27432 | 21 | jugador | 1970-05-31 to 2022-12-18 | 259; sample=0, 1, AGO, ARE, ARG, AUS | 1.42 | enrichment, data explorer, explainability, frontend |
| data/processed/players.csv | jugadores | 10401 | 13 | jugador | 1892-05-09 to 2004-11-20 |  | 0.35 | documentacion o soporte |
| data/processed/squads.csv | jugadores | 13843 | 12 | equipo |  | 263; sample=AGO, ARE, ARG, AUS, AUT, Algeria | 0.42 | documentacion o soporte |
| data/processed/substitutions.csv | jugadores | 10222 | 24 | partido | 1970-05-31 to 2022-12-18 | 259; sample=0, 1, AGO, ARE, ARG, AUS | 1.26 | documentacion o soporte |
| data/processed/awards.csv | otro | 8 | 5 | archivo | 1930 to 1994 |  | 0.00 | documentacion o soporte |
| data/processed/confederations.csv | otro | 6 | 5 | archivo |  |  | 0.00 | documentacion o soporte |
| data/processed/group_standings.csv | otro | 626 | 19 | equipo |  | 257; sample=AGO, ARE, ARG, AUS, AUT, Algeria | 0.00 | documentacion o soporte |
| data/processed/host_countries.csv | otro | 31 | 7 | equipo |  | 62; sample=ARG, Argentina, BRA, Brazil, CAN, CHE | 0.00 | documentacion o soporte |
| data/processed/manager_appointments.csv | otro | 637 | 10 | equipo |  | 263; sample=AGO, ARE, ARG, AUS, AUT, Algeria | 0.14 | documentacion o soporte |
| data/processed/managers.csv | otro | 475 | 7 | archivo |  |  | 0.21 | documentacion o soporte |
| data/processed/referee_appearances.csv | otro | 1248 | 15 | partido | 1930-07-13 to 2022-12-18 |  | 1.77 | documentacion o soporte |
| data/processed/referee_appointments.csv | otro | 668 | 10 | archivo |  |  | 0.00 | documentacion o soporte |
| data/processed/referees.csv | otro | 493 | 10 | archivo |  |  | 0.00 | documentacion o soporte |
| data/processed/stadiums.csv | otro | 240 | 8 | archivo |  |  | 0.00 | documentacion o soporte |
| data/processed/manager_appearances.csv | partidos | 2538 | 17 | partido | 1930-07-13 to 2022-12-18 | 265; sample=0, 1, AGO, ARE, ARG, AUS | 1.66 | documentacion o soporte |
| data/processed/matches.csv | partidos | 1248 | 37 | partido | 1930-07-13 to 2022-12-18 | 265; sample=0, 1, AGO, ARE, ARG, AUS | 0.72 | documentacion o soporte |
| data/processed/team_appearances.csv | partidos | 2496 | 36 | partido | 1930-07-13 to 2022-12-18 | 265; sample=0, 1, AGO, ARE, ARG, AUS | 0.74 | documentacion o soporte |
| data/processed/groups.csv | torneo/grupo | 159 | 7 | grupo |  | 3 | 0.00 | documentacion o soporte |
| data/processed/tournament_stages.csv | torneo/grupo | 155 | 16 | torneo | 1930-07-13 to 2022-12-18 | 8; sample=12, 13, 16, 2, 24, 32 | 0.00 | documentacion o soporte |
| data/processed/tournament_standings.csv | torneo/grupo | 120 | 7 | equipo |  | 89; sample=ARG, AUT, Argentina, Austria, BEL, BGR | 0.00 | documentacion o soporte |
| data/processed/tournaments.csv | torneo/grupo | 30 | 18 | torneo | 1930-07-13 to 2022-12-18 | 6 | 0.00 | documentacion o soporte |
| data/processed/canonical/dim_teams.csv | equipos | 85 | 8 | equipo |  | 255; sample=Algeria, Angola, Argentina, Australia, Austria, Belgium | 0.00 | features, ratings, backtests, data explorer |
| data/processed/canonical/dim_players.csv | jugadores | 10401 | 8 | jugador | 1892-05-09 to 2004-11-20 |  | 0.57 | features, ratings, backtests, data explorer |
| data/processed/canonical/fact_goals.csv | jugadores | 2720 | 12 | jugador |  | 162; sample=Algeria, Angola, Argentina, Australia, Austria, Belgium | 0.00 | features, ratings, backtests, data explorer |
| data/processed/canonical/fact_penalty_kicks.csv | jugadores | 320 | 9 | jugador |  | 64; sample=Argentina, Belgium, Brazil, Bulgaria, Chile, Colombia | 0.00 | features, ratings, backtests, data explorer |
| data/processed/canonical/dim_managers.csv | otro | 475 | 5 | archivo |  |  | 0.00 | features, ratings, backtests, data explorer |
| data/processed/canonical/dim_referees.csv | otro | 493 | 5 | archivo |  |  | 0.00 | features, ratings, backtests, data explorer |
| data/processed/canonical/fact_matches.csv | partidos | 964 | 24 | partido | 1930-07-13 to 2022-12-18 | 170; sample=Algeria, Angola, Argentina, Australia, Austria, Belgium | 2.64 | features, ratings, backtests, data explorer |
| data/processed/canonical/dim_tournaments.csv | torneo/grupo | 22 | 12 | torneo | 1930-07-13 to 2022-12-18 |  | 0.00 | features, ratings, backtests, data explorer |
| data/processed/diagnostics/backtest_coverage_segments.csv | diagnosticos | 12 | 15 | diagnostico |  |  | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/backtest_expanding_window.csv | diagnosticos | 6 | 17 | diagnostico | 1998 to 2022 |  | 11.76 | auditoria, validacion, documentacion |
| data/processed/diagnostics/backtest_leave_one_tournament_out_strict.csv | diagnosticos | 7 | 17 | torneo | 1997 to 2022 |  | 5.88 | auditoria, validacion, documentacion |
| data/processed/diagnostics/backtest_leave_tournament_out.csv | diagnosticos | 60 | 16 | torneo |  |  | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/backtest_recent_era.csv | diagnosticos | 8 | 16 | diagnostico | 1998 to 2022 |  | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/backtest_recent_era_windows.csv | diagnosticos | 3 | 17 | diagnostico | 1998 to 2022 |  | 5.88 | auditoria, validacion, documentacion |
| data/processed/diagnostics/backtest_stress_segments.csv | diagnosticos | 16 | 15 | diagnostico |  |  | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/backtest_temporal.csv | diagnosticos | 10 | 17 | diagnostico | 1974 to 2018 |  | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/calibration_buckets.csv | diagnosticos | 18 | 6 | diagnostico |  |  | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/calibration_candidate_results.csv | diagnosticos | 112 | 15 | diagnostico |  |  | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/calibration_candidate_selection.md | diagnosticos |  | 0 | diagnostico |  |  |  | auditoria, validacion, documentacion |
| data/processed/diagnostics/calibration_reliability_report.md | diagnosticos |  | 0 | diagnostico |  |  |  | auditoria, validacion, documentacion |
| data/processed/diagnostics/calibration_report.md | diagnosticos |  | 0 | diagnostico |  |  |  | auditoria, validacion, documentacion |
| data/processed/diagnostics/data_inventory_model_audit.csv | diagnosticos | 45 | 16 | diagnostico | 2024-07-01 to 2026-06-04 | 15; sample=0, 1093, 118, 21, 221, 30 | 4.58 | auditoria, validacion, documentacion |
| data/processed/diagnostics/draw_lambda_diagnostics.csv | diagnosticos | 448 | 36 | partido | 1998 to 2022 | 71; sample=Algeria, Angola, Argentina, Australia, Austria, Belgium | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/draw_model_candidate_results.csv | diagnosticos | 7 | 23 | diagnostico |  |  | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/draw_model_segment_results.csv | diagnosticos | 70 | 15 | diagnostico |  |  | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/draw_probability_by_rating_gap.csv | diagnosticos | 7 | 10 | diagnostico |  |  | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/draw_reliability_buckets.csv | diagnosticos | 120 | 10 | diagnostico |  |  | 15.33 | auditoria, validacion, documentacion |
| data/processed/diagnostics/draw_reliability_report.md | diagnosticos |  | 0 | diagnostico |  |  |  | auditoria, validacion, documentacion |
| data/processed/diagnostics/draw_score_matrix_diagnostics.csv | diagnosticos | 448 | 27 | partido | 1998 to 2022 | 69; sample=Algeria, Angola, Argentina, Australia, Austria, Belgium | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/enrichment_provenance.csv | diagnosticos | 9 | 8 | diagnostico | 2026-06-04 to 2026-06-04 |  | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/enrichment_validation_report.csv | diagnosticos | 5 | 2 | diagnostico |  |  | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/feature_audit_report.md | diagnosticos |  | 0 | diagnostico |  |  |  | auditoria, validacion, documentacion |
| data/processed/diagnostics/full_data_inventory.csv | diagnosticos | 521 | 23 | diagnostico | 1903 to 2088 | 49; sample=104; sample=ARG, AUS, AUT, Argentina, Australia, Austria, 105; sample=10521.0, 10533.0, 11953.0, 13342.0, 13497.0, 13941.0, 1093; sample=1. FC Slovácko, 1. Fußball- und Sportverein Mainz 05, 1. Fußball-Club Köln, 1. Fußballclub Heidenheim 1846, 1. Fußballclub Union Berlin, 1.FC Heidenheim 1846, 109; sample=0, 1, ARG, AUS, Argentina, Australia, 10; sample=Argentina, Brazil, England, France, Germany, Mexico, 118; sample=Albania, Algeria, Andorra, Argentina, Armenia, Australia | 23.37 | auditoria, validacion, documentacion |
| data/processed/diagnostics/leakage_audit_report.md | diagnosticos |  | 0 | diagnostico |  |  |  | auditoria, validacion, documentacion |
| data/processed/diagnostics/model_baseline_comparison.csv | diagnosticos | 9 | 14 | diagnostico |  |  | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/model_baseline_comparison.md | diagnosticos |  | 0 | diagnostico |  |  |  | auditoria, validacion, documentacion |
| data/processed/diagnostics/model_bias_calibration_report.md | diagnosticos |  | 0 | diagnostico |  |  |  | auditoria, validacion, documentacion |
| data/processed/diagnostics/model_calibration_selected_config.json | diagnosticos | 1 | 5 | diagnostico |  |  |  | auditoria, validacion, documentacion |
| data/processed/diagnostics/model_coverage_tier_report.md | diagnosticos |  | 0 | diagnostico |  |  |  | auditoria, validacion, documentacion |
| data/processed/diagnostics/model_documentation_completion_checklist.csv | diagnosticos | 15 | 4 | diagnostico |  |  | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/model_feature_coverage_by_team.csv | diagnosticos | 221 | 14 | equipo |  | 221; sample=Afghanistan, Albania, Algeria, American Samoa, Andorra, Angola | 12.61 | auditoria, validacion, documentacion |
| data/processed/diagnostics/model_join_coverage.csv | diagnosticos | 7 | 5 | diagnostico |  |  | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/model_metrics_by_coverage_tier.csv | diagnosticos | 10 | 13 | diagnostico |  |  | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/model_metrics_by_strength_tier.csv | diagnosticos | 4 | 13 | diagnostico |  |  | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/model_retrain_candidates.csv | diagnosticos | 112 | 13 | diagnostico |  |  | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/model_retrain_recommendation.md | diagnosticos |  | 0 | diagnostico |  |  |  | auditoria, validacion, documentacion |
| data/processed/diagnostics/model_unmatched_teams.csv | diagnosticos | 14 | 3 | partido |  |  | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/model_v31_backtest_summary.json | diagnosticos | 1 | 4 | diagnostico |  |  |  | auditoria, validacion, documentacion |
| data/processed/diagnostics/model_v31_selected_config.json | diagnosticos | 1 | 6 | diagnostico |  |  |  | auditoria, validacion, documentacion |
| data/processed/diagnostics/model_v31_weight_grid.csv | diagnosticos | 122 | 20 | diagnostico |  |  | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/model_v31_weight_search.csv | diagnosticos | 9 | 15 | diagnostico |  |  | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/model_v31_weight_selection.md | diagnosticos |  | 0 | diagnostico |  |  |  | auditoria, validacion, documentacion |
| data/processed/diagnostics/model_v3_matchup_diagnostics.json | diagnosticos | 1 | 4 | partido |  |  |  | auditoria, validacion, documentacion |
| data/processed/diagnostics/model_v3_team_diagnostics.json | diagnosticos | 1 | 8 | equipo |  |  |  | auditoria, validacion, documentacion |
| data/processed/diagnostics/model_v3_top_20.csv | diagnosticos | 20 | 26 | equipo |  | 21; sample=Argentina, Belgium, Brazil, Colombia, Croatia, Denmark | 3.85 | auditoria, validacion, documentacion |
| data/processed/diagnostics/plots/draw_reliability_global.png | diagnosticos |  | 0 | diagnostico |  |  |  | auditoria, validacion, documentacion |
| data/processed/diagnostics/plots/reliability_draws.png | diagnosticos |  | 0 | diagnostico |  |  |  | auditoria, validacion, documentacion |
| data/processed/diagnostics/plots/reliability_fallback_segment.png | diagnosticos |  | 0 | diagnostico |  |  |  | auditoria, validacion, documentacion |
| data/processed/diagnostics/plots/reliability_global.png | diagnosticos |  | 0 | diagnostico |  |  |  | auditoria, validacion, documentacion |
| data/processed/diagnostics/plots/reliability_xg_segment.png | diagnosticos |  | 0 | diagnostico |  |  |  | auditoria, validacion, documentacion |
| data/processed/diagnostics/reliability_buckets_by_segment.csv | diagnosticos | 320 | 10 | diagnostico |  |  | 15.25 | auditoria, validacion, documentacion |
| data/processed/diagnostics/reliability_buckets_global.csv | diagnosticos | 40 | 10 | diagnostico |  |  | 9.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/score_matrix_validation.csv | diagnosticos | 5 | 15 | diagnostico |  | 20; sample=0.665, 0.9459, 1.2974, 1.3121, 1.4006, 1.4387 | 6.67 | auditoria, validacion, documentacion |
| data/processed/diagnostics/scraperfc_coverage_report.csv | diagnosticos | 221 | 5 | equipo |  | 221; sample=Afghanistan, Albania, Algeria, American Samoa, Andorra, Angola | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/simulation_validation_report.md | diagnosticos |  | 0 | diagnostico |  |  |  | auditoria, validacion, documentacion |
| data/processed/diagnostics/team_enrichment_unmatched.csv | diagnosticos | 4 | 3 | partido |  |  | 0.00 | auditoria, validacion, documentacion |
| data/processed/diagnostics/temporal_validation_audit.md | diagnosticos |  | 0 | diagnostico |  |  |  | auditoria, validacion, documentacion |
| data/processed/diagnostics/temporal_validation_splits.csv | diagnosticos | 41 | 14 | diagnostico | 1930 to 2022 |  | 0.00 | auditoria, validacion, documentacion |
| data/processed/enrichment/player_market_value.csv | market value | 27987 | 7 | jugador | 2005-12-02 to 2026-02-27 | 1093; sample=1. FC Slovácko, 1. Fußball- und Sportverein Mainz 05, 1. Fußball-Club Köln, 1. Fußballclub Heidenheim 1846, 1. Fußballclub Union Berlin, 1.FC Heidenheim 1846 | 0.00 | enrichment, data explorer, explainability, frontend |
| data/processed/enrichment/team_market_value_features.csv | market value | 118 | 8 | equipo |  | 118; sample=Albania, Algeria, Andorra, Argentina, Armenia, Australia | 0.00 | enrichment, data explorer, explainability, frontend |
| data/processed/enrichment/official_squads_statsbomb.csv | xG | 6966 | 20 | jugador | 1958-06-24 to 2022-12-18 | 44; sample=Argentina, Australia, Belgium, Brazil, Cameroon, Canada | 10.39 | enrichment, data explorer, explainability, frontend |
| data/processed/enrichment/player_advanced_stats.csv | xG | 1387 | 14 | jugador |  | 44; sample=Argentina, Australia, Belgium, Brazil, Cameroon, Canada | 0.00 | enrichment, data explorer, explainability, frontend |
| data/processed/enrichment/player_xg_features.csv | xG | 890 | 9 | jugador |  | 44; sample=Argentina, Australia, Belgium, Brazil, Cameroon, Canada | 0.00 | enrichment, data explorer, explainability, frontend |
| data/processed/enrichment/statsbomb_shots_xg.csv | xG | 3904 | 22 | tiro | 1958-06-24 to 2022-12-18 | 44; sample=Argentina, Australia, Belgium, Brazil, Cameroon, Canada | 0.00 | enrichment, data explorer, explainability, frontend |
| data/processed/enrichment/team_enrichment_features.csv | xG | 221 | 22 | equipo | 2026-06-04 to 2026-06-04 | 221; sample=Afghanistan, Albania, Algeria, American Samoa, Andorra, Angola | 50.64 | modelo, rankings, API, frontend |
| data/processed/enrichment/team_xg_features.csv | xG | 44 | 8 | equipo |  | 44; sample=Argentina, Australia, Belgium, Brazil, Cameroon, Canada | 0.00 | documentacion o soporte |
| data/processed/features/team_historical_features.csv | equipos | 85 | 29 | equipo | 1930 to 2022 | 170; sample=Algeria, Angola, Argentina, Australia, Austria, Belgium | 0.00 | features, ratings, backtests, data explorer |
| data/processed/ratings/team_elo_ratings.csv | Elo | 88 | 7 | equipo | 1938 to 2022 | 88; sample=Algeria, Angola, Argentina, Australia, Austria, Belgium | 0.00 | modelo, rankings, API, frontend |
| data/processed/ratings/team_model_ratings_with_fifa.csv | FIFA/ranking | 80 | 31 | equipo | 1930 to 2022 | 88; sample=Algeria, Angola, Argentina, Australia, Austria, Belgium | 8.79 | modelo, rankings, API, frontend |
| data/processed/ratings/team_internal_ratings.csv | equipos | 85 | 12 | equipo |  | 170; sample=Algeria, Angola, Argentina, Australia, Austria, Belgium | 0.00 | modelo, rankings, API, frontend |
| data/processed/ratings/team_model_ratings.csv | equipos | 80 | 24 | equipo | 1930 to 2022 | 83; sample=Algeria, Angola, Argentina, Australia, Austria, Belgium | 1.77 | modelo, rankings, API, frontend |
| data/processed/ratings/team_model_ratings_v2.csv | equipos | 80 | 41 | equipo | 1930 to 2022 | 88; sample=Algeria, Angola, Argentina, Australia, Austria, Belgium | 8.05 | modelo, rankings, API, frontend |
| data/processed/ratings/team_model_ratings_v3.csv | equipos | 221 | 29 | equipo |  | 227; sample=Afghanistan, Albania, Algeria, American Samoa, Andorra, Angola | 31.83 | modelo, rankings, API, frontend |
| data/processed/ratings/team_model_ratings_v31.csv | xG | 221 | 49 | equipo |  | 227; sample=Afghanistan, Albania, Algeria, American Samoa, Andorra, Angola | 38.45 | modelo, rankings, API, frontend |
| data/raw/data-csv/qualified_teams.csv | equipos | 625 | 8 | equipo |  | 263; sample=AGO, ARE, ARG, AUS, AUT, Algeria | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/data-csv/teams.csv | equipos | 88 | 14 | equipo |  | 386; sample=0, 1, AGO, ARE, ARG, AUS | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/qualified_teams.csv | equipos | 625 | 8 | equipo |  | 263; sample=AGO, ARE, ARG, AUS, AUT, Algeria | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/teams.csv | equipos | 88 | 14 | equipo |  | 386; sample=0, 1, AGO, ARE, ARG, AUS | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/award_winners.csv | jugadores | 200 | 12 | equipo |  | 104; sample=ARG, AUS, AUT, Argentina, Australia, Austria | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/bookings.csv | jugadores | 3178 | 26 | partido | 1970-05-31 to 2022-12-18 | 259; sample=0, 1, AGO, ARE, ARG, AUS | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/data-csv/award_winners.csv | jugadores | 200 | 12 | equipo |  | 104; sample=ARG, AUS, AUT, Argentina, Australia, Austria | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/data-csv/bookings.csv | jugadores | 3178 | 26 | partido | 1970-05-31 to 2022-12-18 | 259; sample=0, 1, AGO, ARE, ARG, AUS | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/data-csv/goals.csv | jugadores | 3637 | 27 | partido | 1930-07-13 to 2022-12-18 | 259; sample=0, 1, AGO, ARE, ARG, AUS | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/data-csv/penalty_kicks.csv | jugadores | 396 | 19 | partido | 1982-07-08 to 2022-12-18 | 109; sample=0, 1, ARG, AUS, Argentina, Australia | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/data-csv/player_appearances.csv | jugadores | 27432 | 21 | jugador | 1970-05-31 to 2022-12-18 | 259; sample=0, 1, AGO, ARE, ARG, AUS | 0.00 | enrichment, data explorer, explainability, frontend |
| data/raw/data-csv/players.csv | jugadores | 10401 | 13 | jugador | 1892-05-09 to 2004-11-20 |  | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/data-csv/squads.csv | jugadores | 13843 | 12 | equipo |  | 263; sample=AGO, ARE, ARG, AUS, AUT, Algeria | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/data-csv/substitutions.csv | jugadores | 10222 | 24 | partido | 1970-05-31 to 2022-12-18 | 259; sample=0, 1, AGO, ARE, ARG, AUS | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/goals.csv | jugadores | 3637 | 27 | partido | 1930-07-13 to 2022-12-18 | 259; sample=0, 1, AGO, ARE, ARG, AUS | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/penalty_kicks.csv | jugadores | 396 | 19 | partido | 1982-07-08 to 2022-12-18 | 109; sample=0, 1, ARG, AUS, Argentina, Australia | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/player_appearances.csv | jugadores | 27432 | 21 | jugador | 1970-05-31 to 2022-12-18 | 259; sample=0, 1, AGO, ARE, ARG, AUS | 0.00 | enrichment, data explorer, explainability, frontend |
| data/raw/players.csv | jugadores | 10401 | 13 | jugador | 1892-05-09 to 2004-11-20 |  | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/squads.csv | jugadores | 13843 | 12 | equipo |  | 263; sample=AGO, ARE, ARG, AUS, AUT, Algeria | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/substitutions.csv | jugadores | 10222 | 24 | partido | 1970-05-31 to 2022-12-18 | 259; sample=0, 1, AGO, ARE, ARG, AUS | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/awards.csv | otro | 8 | 5 | archivo | 1930 to 1994 |  | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/confederations.csv | otro | 6 | 5 | archivo |  |  | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/data-csv/awards.csv | otro | 8 | 5 | archivo | 1930 to 1994 |  | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/data-csv/confederations.csv | otro | 6 | 5 | archivo |  |  | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/data-csv/group_standings.csv | otro | 626 | 19 | equipo |  | 257; sample=AGO, ARE, ARG, AUS, AUT, Algeria | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/data-csv/host_countries.csv | otro | 31 | 7 | equipo |  | 62; sample=ARG, Argentina, BRA, Brazil, CAN, CHE | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/data-csv/manager_appointments.csv | otro | 637 | 10 | equipo |  | 263; sample=AGO, ARE, ARG, AUS, AUT, Algeria | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/data-csv/managers.csv | otro | 475 | 7 | archivo |  |  | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/data-csv/referee_appearances.csv | otro | 1248 | 15 | partido | 1930-07-13 to 2022-12-18 |  | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/data-csv/referee_appointments.csv | otro | 668 | 10 | archivo |  |  | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/data-csv/referees.csv | otro | 493 | 10 | archivo |  |  | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/data-csv/stadiums.csv | otro | 240 | 8 | archivo |  |  | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/group_standings.csv | otro | 626 | 19 | equipo |  | 257; sample=AGO, ARE, ARG, AUS, AUT, Algeria | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/host_countries.csv | otro | 31 | 7 | equipo |  | 62; sample=ARG, Argentina, BRA, Brazil, CAN, CHE | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/manager_appointments.csv | otro | 637 | 10 | equipo |  | 263; sample=AGO, ARE, ARG, AUS, AUT, Algeria | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/managers.csv | otro | 475 | 7 | archivo |  |  | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/referee_appearances.csv | otro | 1248 | 15 | partido | 1930-07-13 to 2022-12-18 |  | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/referee_appointments.csv | otro | 668 | 10 | archivo |  |  | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/referees.csv | otro | 493 | 10 | archivo |  |  | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/stadiums.csv | otro | 240 | 8 | archivo |  |  | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/data-csv/manager_appearances.csv | partidos | 2538 | 17 | partido | 1930-07-13 to 2022-12-18 | 265; sample=0, 1, AGO, ARE, ARG, AUS | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/data-csv/matches.csv | partidos | 1248 | 37 | partido | 1930-07-13 to 2022-12-18 | 265; sample=0, 1, AGO, ARE, ARG, AUS | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/data-csv/team_appearances.csv | partidos | 2496 | 36 | partido | 1930-07-13 to 2022-12-18 | 265; sample=0, 1, AGO, ARE, ARG, AUS | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/manager_appearances.csv | partidos | 2538 | 17 | partido | 1930-07-13 to 2022-12-18 | 265; sample=0, 1, AGO, ARE, ARG, AUS | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/matches.csv | partidos | 1248 | 37 | partido | 1930-07-13 to 2022-12-18 | 265; sample=0, 1, AGO, ARE, ARG, AUS | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/team_appearances.csv | partidos | 2496 | 36 | partido | 1930-07-13 to 2022-12-18 | 265; sample=0, 1, AGO, ARE, ARG, AUS | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/data-csv/groups.csv | torneo/grupo | 159 | 7 | grupo |  | 3 | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/data-csv/tournament_stages.csv | torneo/grupo | 155 | 16 | torneo | 1930-07-13 to 2022-12-18 | 8; sample=12, 13, 16, 2, 24, 32 | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/data-csv/tournament_standings.csv | torneo/grupo | 120 | 7 | equipo |  | 89; sample=ARG, AUT, Argentina, Austria, BEL, BGR | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/data-csv/tournaments.csv | torneo/grupo | 30 | 18 | torneo | 1930-07-13 to 2022-12-18 | 6 | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/groups.csv | torneo/grupo | 159 | 7 | grupo |  | 3 | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/tournament_stages.csv | torneo/grupo | 155 | 16 | torneo | 1930-07-13 to 2022-12-18 | 8; sample=12, 13, 16, 2, 24, 32 | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/tournament_standings.csv | torneo/grupo | 120 | 7 | equipo |  | 89; sample=ARG, AUT, Argentina, Austria, BEL, BGR | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/raw/tournaments.csv | torneo/grupo | 30 | 18 | torneo | 1930-07-13 to 2022-12-18 | 6 | 0.00 | fuente historica, canonicalizacion, data explorer |
| data/reports/exports/sample_rankings_report.xlsx | FIFA/ranking |  | 0 | ranking |  |  |  | documentacion o soporte |
| data/reports/exports/sample_rankings_report_metadata.json | FIFA/ranking | 1 | 4 | ranking | 2026 to 2026 |  |  | documentacion o soporte |
| data/reports/exports/sample_rankings_report_rankings.csv | FIFA/ranking | 25 | 8 | equipo |  | 25; sample=Algeria, Argentina, Austria, Belgium, Brazil, Colombia | 0.00 | documentacion o soporte |
| data/reports/backtesting/poisson_diagnostics_summary.json | diagnosticos | 1 | 7 | diagnostico | 1930 to 2022 |  |  | documentacion o soporte |
| data/reports/raw_data_profile.json | jugadores | 1 | 27 | archivo |  |  |  | documentacion o soporte |
| data/reports/backtesting/model_vs_baseline_comparison.json | otro | 1 | 7 | archivo |  |  |  | documentacion o soporte |
| data/reports/backtesting/poisson_accuracy_by_confidence.csv | otro | 5 | 3 | archivo |  |  | 0.00 | documentacion o soporte |
| data/reports/backtesting/poisson_accuracy_by_year.csv | otro | 22 | 3 | archivo | 1930 to 2022 |  | 0.00 | documentacion o soporte |
| data/reports/backtesting/poisson_backtest_summary.json | otro | 1 | 13 | archivo | 1930 to 2022 |  |  | documentacion o soporte |
| data/reports/backtesting/poisson_prediction_distribution.json | otro | 1 | 3 | archivo |  |  |  | documentacion o soporte |
| data/reports/backtesting/poisson_result_distribution.json | otro | 1 | 3 | archivo |  |  |  | documentacion o soporte |
| data/reports/data_dictionary.csv | otro | 410 | 9 | archivo |  |  | 0.00 | documentacion o soporte |
| data/reports/exports/sample_brazil_vs_germany_prediction.xlsx | otro |  | 0 | archivo |  |  |  | documentacion o soporte |
| data/reports/exports/sample_brazil_vs_germany_prediction_metadata.json | otro | 1 | 5 | archivo | 2026 to 2026 |  |  | documentacion o soporte |
| data/reports/exports/sample_brazil_vs_germany_prediction_prediction.csv | otro | 11 | 2 | archivo |  |  | 0.00 | documentacion o soporte |
| data/reports/exports/sample_world_cup_2026_simulation.xlsx | otro |  | 0 | archivo |  |  |  | documentacion o soporte |
| data/reports/exports/sample_world_cup_2026_simulation_champion_probabilities.csv | otro | 13 | 2 | archivo |  | 13; sample=Argentina, Belgium, Brazil, Croatia, Czech Republic, Ecuador | 0.00 | documentacion o soporte |
| data/reports/exports/sample_world_cup_2026_simulation_final_appearance_probabilities.csv | otro | 21 | 2 | archivo |  | 21; sample=Argentina, Belgium, Bosnia and Herzegovina, Brazil, Bulgaria, Croatia | 0.00 | documentacion o soporte |
| data/reports/exports/sample_world_cup_2026_simulation_metadata.json | otro | 1 | 5 | archivo | 2026 to 2026 |  |  | documentacion o soporte |
| data/reports/exports/sample_world_cup_2026_simulation_quarterfinal_appearance_probabilities.csv | otro | 45 | 2 | archivo |  | 45; sample=Algeria, Argentina, Australia, Austria, Belgium, Bosnia and Herzegovina | 0.00 | documentacion o soporte |
| data/reports/exports/sample_world_cup_2026_simulation_round_of_16_probabilities.csv | otro | 47 | 2 | archivo |  | 47; sample=Algeria, Argentina, Australia, Austria, Belgium, Bosnia and Herzegovina | 0.00 | documentacion o soporte |
| data/reports/exports/sample_world_cup_2026_simulation_round_of_32_probabilities.csv | otro | 48 | 2 | archivo |  | 48; sample=Algeria, Argentina, Australia, Austria, Belgium, Bosnia and Herzegovina | 0.00 | documentacion o soporte |
| data/reports/exports/sample_world_cup_2026_simulation_semifinal_appearance_probabilities.csv | otro | 32 | 2 | archivo |  | 32; sample=Algeria, Argentina, Australia, Belgium, Bosnia and Herzegovina, Brazil | 0.00 | documentacion o soporte |
| data/reports/simulations/sample_batch_simulation_results.csv | otro | 5 | 26 | partido |  | 40; sample=0.3384, 0.3547, 0.3726, 0.3736, 0.3779, 0.3781 | 3.85 | simulador, auditoria operativa |
| data/reports/simulations/sample_batch_simulation_summary.json | otro | 0 | 10 | archivo | 2026 to 2026 |  |  | simulador, auditoria operativa |
| data/reports/simulations/world_cup_2026_sample_runs.csv | otro | 100 | 7 | archivo |  | 200; sample=["Algeria", "Peru", "Argentina", "England", "Chile", "Czech Republic", "Brazil", "Nigeria", "Netherlands", "Bosnia and Herzegovina", "Morocco", "Portugal", "Italy", "Hungary", "France", "Belgium"], ["Argentina", "England", "Colombia", "Netherlands", "Algeria", "Sweden", "France", "Germany", "Romania", "Switzerland", "Portugal", "Poland", "Paraguay", "Morocco", "Mexico", "Spain"], ["Argentina", "Russia", "Colombia", "Netherlands", "Algeria", "Sweden", "France", "Germany", "Romania", "Switzerland", "Portugal", "Poland", "Chile", "South Korea", "Mexico", "Ecuador", "Spain", "Bosnia and Herzegovina", "Morocco", "Paraguay", "Hungary", "Senegal", "Japan", "Tunisia", "Bulgaria", "Austria", "Cameroon", "Denmark", "Uruguay", "Nigeria", "England", "Peru"], ["Argentina", "Spain", "Denmark", "England", "Italy", "Uruguay", "Australia", "Hungary", "Ghana", "United States", "Algeria", "Senegal", "Sweden", "France", "Cameroon", "Portugal", "Republic of Ireland", "Chile", "Paraguay", "Japan", "Ecuador", "Belgium", "Costa Rica", "Morocco", "South Korea", "Austria", "Romania", "Turkey", "Croatia", "Switzerland", "Northern Ireland", "Peru"], ["Argentina", "Spain", "Hungary", "Germany", "Italy", "France", "Scotland", "United States", "Brazil", "Netherlands", "Uruguay", "Bulgaria", "England", "Costa Rica", "Croatia", "Ecuador", "Peru", "Czech Republic", "Portugal", "Belgium", "Republic of Ireland", "Mexico", "Japan", "Chile", "Ghana", "Nigeria", "Switzerland", "Paraguay", "Denmark", "Sweden", "Turkey", "Cameroon"], ["Argentina", "Turkey", "Sweden", "Paraguay", "Denmark", "Switzerland", "Nigeria", "Ghana", "Brazil", "Netherlands", "Uruguay", "Republic of Ireland", "Belgium", "Portugal", "Czech Republic", "Peru"] | 0.00 | simulador, auditoria operativa |
| data/reports/simulations/world_cup_2026_sample_summary.json | otro | 1 | 10 | archivo | 2026 to 2026 |  |  | simulador, auditoria operativa |
| data/reports/simulations/world_cup_2026_validation_report.json | otro | 1 | 10 | archivo | 2026 to 2026 |  |  | simulador, auditoria operativa |
| data/reports/backtesting/naive_baseline_results.csv | partidos | 964 | 14 | partido | 1930 to 2022 | 85; sample=Algeria, Angola, Argentina, Australia, Austria, Belgium | 9.37 | documentacion o soporte |
| data/reports/backtesting/poisson_backtest_results.csv | partidos | 964 | 21 | partido | 1930 to 2022 | 85; sample=Algeria, Angola, Argentina, Australia, Austria, Belgium | 11.65 | documentacion o soporte |
| data/reports/backtesting/poisson_skipped_matches.csv | partidos | 155 | 6 | partido | 1930 to 1998 | 49; sample=Algeria, Argentina, Australia, Austria, Belgium, Bolivia | 0.00 | documentacion o soporte |
| data/reports/exports/sample_brazil_vs_germany_match_simulation.xlsx | partidos |  | 0 | partido |  |  |  | documentacion o soporte |
| data/reports/exports/sample_brazil_vs_germany_match_simulation_metadata.json | partidos | 1 | 6 | partido | 2026 to 2026 |  |  | documentacion o soporte |
| data/reports/exports/sample_brazil_vs_germany_match_simulation_summary.csv | partidos | 21 | 2 | partido |  |  | 0.00 | documentacion o soporte |
| data/reports/exports/sample_brazil_vs_germany_match_simulation_top_scorelines.csv | partidos | 10 | 3 | partido |  |  | 0.00 | documentacion o soporte |
| data/reports/simulations/match_simulation_mexico_vs_united_states.csv | partidos | 10000 | 16 | partido |  | 13; sample=0, 1, 2, 3, 4, 5 | 0.00 | simulador, auditoria operativa |
| data/reports/simulations/match_simulation_mexico_vs_united_states_summary.json | partidos | 10 | 22 | partido |  |  |  | simulador, auditoria operativa |
| data/reports/backtesting/poisson_accuracy_by_tournament.csv | torneo/grupo | 22 | 4 | torneo |  |  | 0.00 | documentacion o soporte |
| data/reports/simulations/sample_tournament_runs.csv | torneo/grupo | 1000 | 5 | torneo |  |  | 0.00 | simulador, auditoria operativa |
| data/reports/simulations/sample_tournament_summary.json | torneo/grupo | 1 | 7 | torneo | 2026 to 2026 |  |  | simulador, auditoria operativa |
| data/scenarios/sample_tournament_8_teams.csv | equipos | 8 | 5 | equipo |  | 8; sample=Argentina, Brazil, France, Germany, Mexico, Portugal | 0.00 | documentacion o soporte |
| data/scenarios/sample_world_cup_2026_48_teams.csv | equipos | 48 | 5 | equipo |  | 48; sample=Algeria, Argentina, Australia, Austria, Belgium, Bosnia and Herzegovina | 0.00 | documentacion o soporte |
| data/scenarios/sample_fixtures.csv | otro | 5 | 7 | partido |  | 10; sample=Argentina, Brazil, England, France, Germany, Mexico | 0.00 | documentacion o soporte |
