# WC2026 Analytics Pro Deployment MVP

This document prepares the private beta for deployment. It does not perform a real deployment and does not include paid subscriptions, a production user database, or payment-provider setup.

## Architecture

The MVP is designed as two separate services:

1. Backend API
   - FastAPI
   - Uvicorn
   - Default port: `8000`
   - Entrypoint: `backend.api.main:app`

2. Frontend in Docker Compose
   - Streamlit
   - Default port: `8501`
   - Entrypoint: `frontend/streamlit_app/app.py`
   - Consumes the backend through `API_BASE_URL`

3. Premium React frontend
   - Next.js
   - Local development path: `frontend/react_app`
   - Default port: `3000`
   - Consumes the backend through `NEXT_PUBLIC_API_BASE_URL`
   - This is the primary premium product UI. The current Docker Compose file still deploys the legacy Streamlit frontend.

The frontend must not assume localhost in production. Set `API_BASE_URL` to the backend service URL provided by your deployment platform.

## Environment Variables

Recommended variables:

```bash
APP_ENV=development
API_HOST=127.0.0.1
API_PORT=8000
API_BASE_URL=http://127.0.0.1:8000
STREAMLIT_SERVER_PORT=8501
MAX_API_TOURNAMENTS=1000
MAX_API_OFFICIAL_TOURNAMENTS=50000
MAX_API_MATCH_SIMULATIONS=100000
BETA_AUTH_ENABLED=true
JWT_SECRET_KEY=replace-with-a-long-random-secret
CORS_ALLOWED_ORIGINS=https://wc2026.draftanalytica.com,http://localhost:3000,http://127.0.0.1:3000
```

Do not commit a real `.env` file with secrets. When `BETA_AUTH_ENABLED=true`, `JWT_SECRET_KEY` must be a long non-placeholder value or login will fail closed.

## Local Development

Install dependencies:

```bash
pip install -r requirements.txt
```

Run tests:

```bash
python -m pytest -p no:cacheprovider
```

Check deploy readiness:

```bash
python scripts/check_deploy_ready.py
```

Run the backend:

```bash
uvicorn backend.api.main:app --reload
```

Run the frontend in a second terminal:

```bash
streamlit run frontend/streamlit_app/app.py
```

Run the premium React frontend in a second terminal:

```bash
cd frontend/react_app
npm install
npm run dev
```

Optional runner scripts:

```bash
python scripts/run_backend.py
python scripts/run_frontend.py
```

## Docker Compose

Build and run both services locally:

```bash
docker compose up --build
```

Compose exposes:

- Backend: `http://127.0.0.1:8000`
- Streamlit frontend: `http://127.0.0.1:8501`

The frontend service uses:

```bash
API_BASE_URL=http://backend:8000
```

This URL is valid inside the Docker Compose network.

## Generic Platform Notes

For Railway, Render, DigitalOcean App Platform, Fly.io, or a VPS with Docker:

- Deploy backend and frontend as separate services.
- Use `Dockerfile.backend` for the API service.
- Use `Dockerfile.frontend` for the Streamlit service, or add a dedicated Next.js Dockerfile before deploying the premium React UI as the public frontend.
- Configure the frontend `API_BASE_URL` with the public or internal backend URL from the platform.
- Keep `.env` out of version control.
- Ensure the required data artifacts are available in the deployed image or mounted volume. For the premium current product this includes `team_model_ratings_v3.csv`, `team_elo_ratings.csv`, FIFA latest ranking, official WC2026 groups, and team aliases.

## Backend Command

```bash
uvicorn backend.api.main:app --host 0.0.0.0 --port 8000
```

## Frontend Command

```bash
streamlit run frontend/streamlit_app/app.py --server.port 8501 --server.address 0.0.0.0
```

## Current Limitations

- No real payments.
- No Mercado Pago or Stripe integration.
- No PostgreSQL user database.
- No official FIFA 2026 fixture scraping.
- Private beta auth uses local JSON users and JWT, not a managed identity provider.
- The sample World Cup 2026 scenario is not an official FIFA forecast.
- Internal scores are not official FIFA rankings or betting guarantees.
- `ensemble_v3` uses internal Elo plus FIFA fields and historical model signals; it is still probabilistic analytics.

## FIFA Ranking Data In Deployments

If the deployed app should show official FIFA ranking fields, include or generate:

- `data/external/fifa/fifa_mens_ranking_latest.csv`
- `data/processed/ratings/team_model_ratings_with_fifa.csv`

Recommended pre-deploy commands:

```bash
python scripts/update_fifa_ranking.py
python scripts/merge_fifa_rankings.py
python scripts/validate_official_wc2026_groups.py
python scripts/build_elo_ratings.py
python scripts/build_team_model_ratings_v3.py
```

The FIFA website can change and may not expose stable static tables. If best-effort fetch fails, use the manual CSV workflow:

```bash
python scripts/build_fifa_ranking_template.py
```

Then fill `data/external/fifa/fifa_mens_ranking_manual.csv` with official FIFA/Coca-Cola Men's World Ranking data before running the update and merge commands.

## Official WC2026 Groups And Ensemble V3

The official group simulator uses local files only:

- `data/external/fifa/world_cup_2026_groups_official.csv`
- `data/external/fifa/team_name_aliases.csv`
- `data/processed/ratings/team_elo_ratings.csv`
- `data/processed/ratings/team_model_ratings_v3.csv`

Smoke-test the official simulator before deployment:

```bash
python scripts/run_official_wc2026_simulation.py --n-tournaments 100 --model-version ensemble_v3
```

The endpoint `POST /simulate/world-cup-2026/official` uses the official groups file. If the complete official bracket mapping is not loaded as fixture data, the engine uses a documented deterministic bracket approximation.
