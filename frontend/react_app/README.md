# WC2026 Analytics Pro React Frontend

Frontend premium en Next.js para WC2026 Analytics Pro. Streamlit queda como app legacy/admin; esta app consume FastAPI como API principal.

## Requisitos

- Node.js 18+
- Backend FastAPI corriendo en `http://127.0.0.1:8000`

## Configuracion

```bash
cp .env.example .env.local
```

Variable principal:

```bash
NEXT_PUBLIC_API_BASE_URL=https://api-wc2026.draftanalytica.com
```

Para desarrollo local sin tunel puedes usar:

```bash
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```

Despues de cambiar `.env.local`, reinicia `npm run dev`.

## Comandos

Backend:

```bash
cd R:\worldcup_analytics_pro
uvicorn backend.api.main:app --reload
```

React:

```bash
npm install
npm run dev
```

Abrir:

```text
http://localhost:3000
```

Validacion local:

```bash
npm run typecheck
npm run lint
npm run build
```

## Rutas

- `/`
- `/dashboard`
- `/rankings`
- `/teams`
- `/match-center`
- `/simulator`
- `/groups`
- `/reports`
- `/methodology`

## Notas

- No hay login real.
- No hay pagos reales.
- Los estados de datos pendientes indican cuando una pagina no tiene respuesta real del backend.
- El predictor de partido usa v4.1 para probabilidades 1X2 y Poisson v3.1 para lambdas/marcadores auxiliares.
- El simulador oficial es hibrido: combina ambas capas y reporta sus versiones por separado.
- xG, mercado y jugadores son contexto con cobertura parcial; no son senales centrales del softmax v4.1 salvo indicacion explicita.
- El acceso beta privado puede activarse con `BETA_AUTH_ENABLED=true` en FastAPI.
- El modo publico default del torneo es `remaining_conditional`; fija resultados completados y simula pendientes.
- Streamlit sigue disponible como interfaz legacy/admin en `frontend/streamlit_app`.
- El frontend consume FastAPI mediante `NEXT_PUBLIC_API_BASE_URL`.
- Las paginas no deben mostrar nombres tecnicos de columnas al usuario final. Usa `displayLabels.ts`, `formatters.ts` y `adapters.ts`.

## Endpoints consumidos

- `GET /health`
- `GET /rankings/model`
- `GET /world-cup-2026/official-groups`
- `GET /world-cup-2026/group-matches`
- `GET /world-cup-2026/bracket-slots`
- `GET /system/runtime`
- `GET /auth/beta-status`
- `POST /auth/login`
- `GET /auth/me`
- `POST /feedback`
- `GET /feedback` solo admin
- `POST /predict/match`
- `POST /simulate/match`
- `POST /simulate/world-cup-2026/official`
- `POST /simulate/world-cup-2026/official/once`
- `POST /simulate/world-cup-2026/sample`
- `POST /simulate/world-cup-2026/custom`

Endpoints opcionales con fallback visual:

- `GET /data/catalog`
- `GET /analytics/teams/historical`
- `GET /data/official-groups` se mantiene como alias de compatibilidad para grupos oficiales.

## Paginas conectadas a data real

- Dashboard: health, rankings y grupos oficiales.
- Rankings: rankings reales del backend y grupos oficiales para contexto.
- Selecciones: rankings reales y grupos oficiales.
- Centro de Partido: prediccion y simulacion reales.
- Simulador: grupos oficiales, 72 fixtures de grupo, bracket slots, simulacion unica con desglose completo y Monte Carlo oficial con fallback controlado al sample si el oficial falla.
- Grupos: endpoint oficial de grupos.
- Reportes: descargas reales de rankings y grupos cargados.

## Adapters

`src/lib/api.ts` debe quedarse como cliente HTTP. La transformacion de contratos crudos vive en:

- `src/lib/adapters.ts`
- `src/lib/displayLabels.ts`
- `src/lib/formatters.ts`

Cuando agregues un endpoint, agrega un adapter antes de pasar datos a componentes visuales.

## Simulador Mundial 2026 oficial

La ruta `/simulator` separa dos flujos:

- `POST /simulate/world-cup-2026/official/once`: una corrida completa con partidos de grupo, tablas, mejores terceros, bracket, final y campeon.
- `POST /simulate/world-cup-2026/official`: Monte Carlo agregado con probabilidades de campeon, final, rondas, grupo y eliminacion.

Los partidos de grupo se cargan desde `GET /world-cup-2026/group-matches` y el bracket desde `GET /world-cup-2026/bracket-slots`. No se hardcodean fechas ni fixture oficial no cargado como dato.

## Rendimiento local

La pestaña `/simulator` permite seleccionar:

- 100, 1,000, 5,000, 10,000, 25,000 o 50,000 torneos.
- 500, 1,000, 5,000, 10,000, 50,000 o 100,000 simulaciones por partido.
- Motor rapido analitico o motor legacy detallado.
- Modo de resultados: Monte Carlo realista, favorito gana, marcador mas probable o marcador esperado.
- Modo de calibracion: Realista FIFA, Balanceado o Camino favorito.
- Maximo de goles para la matriz Poisson analitica.
- Backend Auto, CPU o GPU experimental.
- Batch size 100, 500, 1,000 o 2,500.

El panel "Rendimiento local" consume `GET /system/runtime` para mostrar CPU, GPU, CUDA y backend recomendado. Si CuPy/PyTorch CUDA no esta instalado, el backend cae a CPU sin romper la UI.

El motor rapido de `POST /simulate/world-cup-2026/official` usa cache analitico de probabilidades Poisson y no ejecuta `n_match_simulations` dentro de cada partido. Ese campo se conserva por compatibilidad con el contrato de API y con el motor legacy.

Los modos deterministas ayudan a separar analisis de expectativa y aleatoriedad:

- **Monte Carlo realista**: permite sorpresas porque muestrea desde probabilidades.
- **Favorito gana**: el resultado 1X2 favorito avanza.
- **Marcador mas probable**: usa el marcador exacto de mayor probabilidad.
- **Marcador esperado**: redondea goles esperados.

## Acceso beta privado

Cuando FastAPI responde `GET /auth/beta-status` con `enabled=true`, la app redirige a `/login`.

Flujo:

1. Usuario beta entra con usuario y contrasena.
2. FastAPI devuelve JWT.
3. React guarda el token localmente.
4. `api.ts` envia `Authorization: Bearer <token>` en las llamadas.
5. La topbar muestra nombre, rol y boton "Cerrar sesion".

No hay registro publico, pagos, OAuth ni recuperacion de contrasena.

## Feedback beta

El boton flotante "Enviar sugerencia" envia comentarios a:

```text
POST /feedback
```

Los admins pueden revisar comentarios en:

```text
/admin/feedback
```

Categorias visibles para beta:

- Error visual
- Resultado extrano del modelo
- Problema en celular
- Grafica dificil de leer
- Sugerencia de contenido
- Otro

El formulario tambien guarda pagina actual, dispositivo y severidad.

## Graficas responsive

Las barras horizontales principales usan `ResponsiveHorizontalBarChart`, con etiquetas visibles,
tooltip nativo por titulo, truncado inteligente, scroll horizontal en celular y control "Ver mas / Ver menos".
## Phase 27 — Real Data, Data Explorer and PDF Reports

El frontend React premium consume FastAPI como fuente principal. La base URL se configura con:

```env
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000
```

### Endpoints usados

- `GET /health`
- `GET /rankings/model`
- `GET /world-cup-2026/official-groups`
- `POST /predict/match`
- `POST /simulate/match`
- `POST /simulate/world-cup-2026/official`
- `GET /data/catalog`
- `GET /data/table/{table_name}`
- `GET /data/table/{table_name}/schema`
- `GET /reports/team/{team}/pdf`
- `GET /reports/matchup/pdf`
- `GET /reports/tournament-summary/pdf`
- `GET /reports/group/{group}/pdf`

### Rutas conectadas a data real

- `/dashboard`
- `/rankings`
- `/teams`
- `/match-center`
- `/simulator`
- `/groups`
- `/reports`
- `/data-explorer`
- `/players`
- `/matches`
- `/goals`
- `/model-features`

### Regla de UX copy

Los componentes no deben mostrar nombres tecnicos crudos como `model_score_v3` o `team_name` al usuario final. Usa `displayLabels.ts` y `formatters.ts` para etiquetas profesionales en español.
