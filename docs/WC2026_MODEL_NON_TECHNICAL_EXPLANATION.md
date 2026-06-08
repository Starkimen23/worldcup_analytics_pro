# Explicacion no tecnica del modelo WC2026

## Que hace

La plataforma estima que tan probable es que una seleccion gane, empate o pierda
un partido, y luego usa esas probabilidades para simular el torneo muchas veces.

## De donde sale la informacion

Usa resultados historicos de Mundiales, ranking FIFA, ratings tipo Elo, datos de
xG de StatsBomb cuando existen y valores de mercado de Transfermarkt cuando hay
cobertura.

## Como piensa el modelo

Primero ordena equipos con una base muy fuerte de FIFA y datos historicos. Luego
ajusta un poco cuando hay senales avanzadas: xG y valor de plantilla. Si no hay
datos avanzados para una seleccion, no inventa informacion; se queda con la base.

## Como calcula un partido

Convierte la fortaleza de cada seleccion en goles esperados. Despues calcula la
probabilidad de muchos marcadores posibles: 0-0, 1-0, 1-1, 2-1, etc. Sumando esos
marcadores obtiene victoria, empate y derrota.

## Como simula el Mundial

Corre el torneo muchas veces. En cada corrida juega grupos y eliminatorias con
marcadores probables. Al final cuenta cuantas veces cada seleccion fue campeona,
llego a final, semifinal, cuartos, octavos o quedo eliminada.

## Que significa una probabilidad

Si una seleccion tiene 40% de ganar, no significa que ganara seguro. Significa
que en muchos escenarios similares ganaria alrededor de 4 de cada 10.

## Que limitaciones tiene

No sabe alineaciones confirmadas, lesiones de ultimo minuto, clima, arbitraje ni
momentos emocionales. Tambien algunos datos avanzados no cubren a todos los
equipos por igual.

## Como se debe leer en la app

Leerlo como una herramienta de analisis probabilistico. Las mejores pantallas
muestran probabilidades, marcadores probables, explicaciones y advertencias de
cobertura.
