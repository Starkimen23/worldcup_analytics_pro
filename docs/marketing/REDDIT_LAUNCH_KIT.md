# Reddit Launch Kit: Draft Analytica

Use these posts manually from the Draft Analytica account. Do not paste account credentials into scripts, docs or environment variables.

## Post 1: Sports Analytics / Data Science

Title:

```text
I built a WC2026 simulator that treats brackets as scenarios, not predictions
```

Body:

```text
I have been building Draft Analytica, a football analytics platform starting with a Copa del Mundo 2026 edition.

The core design choice is this: the bracket is not the prediction. The probability distribution is.

The simulator runs tournament paths with different random seeds, then aggregates champion, final, semifinal, knockout and group-elimination probabilities. A single bracket is useful as a visual scenario, but the real analytical output is the probability table.

The match layer separates 1X2 probabilities from scorelines. The current main model is Draft Analytica v4.1, a calibrated model trained on international football history with Elo/form/context features. Scorelines and heatmaps are handled by a Poisson v3.1 auxiliary engine.

I am not positioning this as a betting app or a certainty machine. The goal is to make football conversations more measurable: fewer hot takes, more context.

I would value feedback from people who work with sports models or football data:

- What uncertainty view would you add first?
- Would you rather see calibration charts or team-level feature explanations?
- What would make a World Cup simulator feel trustworthy to you?

Draft Analytica is currently opening the first paid World Cup Pass users while I keep improving the product.
```

Soft CTA comment:

```text
If anyone wants to try the current WC2026 version, I can share the link. I am especially interested in feedback on the Match Center and tournament probability views.
```

## Post 2: Football Community

Title:

```text
Estoy construyendo una plataforma mexicana de datos para seguir el Mundial 2026
```

Body:

```text
Hola. Estoy construyendo Draft Analytica, una plataforma de inteligencia futbolistica que empieza con una edicion especial para Copa del Mundo 2026.

La idea nace de algo muy personal: me gusta analizar futbol con datos, no solo con intuicion. Jugadores, selecciones, torneos, estadios, mercado, estadisticas, probabilidades y escenarios.

La primera version incluye:

- Simulador del Mundial 2026.
- Simulador de partido con probabilidades 1X2.
- Rankings de selecciones.
- Data explorer.
- Jugadores y selecciones.
- Reportes y escenarios.

No es una app de apuestas ni una quiniela. Es una forma de vivir el futbol con emocion, pero tambien con contexto.

La vision es mas grande que el Mundial: despues quiero construir modulos para Liga MX, Premier League, Liga Española, analisis de jugadores, mercado de fichajes y APIs deportivas.

Me interesa mucho feedback de aficionados, creadores y gente que analice futbol:

- Que vista les serviria mas durante el Mundial?
- Probabilidades por partido?
- Rutas de clasificacion?
- Comparador de selecciones?
- Perfil de jugadores?

Draft Analytica quiere poner a Mexico en la conversacion de inteligencia futbolistica.
```

Soft CTA comment:

```text
Ya esta disponible el World Cup Pass para quienes quieran probar la version completa. Si alguien quiere verlo, comparto el link por aqui.
```

## Post 3: Founder Story

Title:

```text
Draft Analytica: futbol, datos y una obsesion que empezo como aficionado
```

Body:

```text
Draft Analytica nace de una obsesion: el futbol y los datos.

No quiero construir solo una app para ver probabilidades del Mundial. Quiero construir una empresa de datos futbolisticos con vision global.

Como aficionado, siempre me ha gustado analizar que jugadores llegan, quienes se van, que estadisticas dejaron, que perfiles podrian reemplazarlos y que informacion existe detras de cada decision deportiva. Muchas veces esa data esta dispersa, incompleta o no esta al alcance de todos.

La primera version empieza con Copa del Mundo 2026 porque el Mundial es el escenario perfecto para demostrarlo:

- Modelos predictivos.
- Simulaciones de torneo.
- Analisis de selecciones.
- Visualizaciones.
- Inteligencia de jugadores.
- Reportes.

Pero la meta es seguir hacia Liga MX, Premier League, Liga Española, mercado de fichajes, scouting, APIs deportivas y productos para medios, clubes, creadores y aficionados.

El futbol no solo vive en el marcador. Vive en los datos, en los jugadores, en las decisiones, en los contextos y en las historias que todavia no se han contado.

Me encantaria recibir feedback de la comunidad.
```

## Comment Reply Bank

When someone asks if it predicts winners:

```text
Predice probabilidades, no certezas. La diferencia es importante: el modelo no dice "esto va a pasar", sino "este escenario aparece con esta frecuencia/probabilidad bajo los datos actuales".
```

When someone asks if it is for betting:

```text
No lo estoy posicionando como app de apuestas. La idea es analitica futbolistica: contexto, simulaciones, rankings, reportes y conversacion mejor informada.
```

When someone asks what makes it different:

```text
No es solo un modelo aislado. La plataforma combina modelo, simulador de torneo, Match Center, scorelines auxiliares, data explorer, perfiles de selecciones/jugadores, documentacion metodologica y pipeline de datos.
```

When someone asks for the link:

```text
Claro. La version actual es Copa del Mundo 2026 by Draft Analytica y el acceso completo esta en el World Cup Pass. Link: [pegar URL publica]
```
