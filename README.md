# Personal Finance Tracker

Personal Finance Tracker is a private budgeting and transaction-analysis app. It imports CSV statements, categorizes transactions, tracks monthly budgets, and surfaces spending and recurring-payment summaries.

## Architecture

```mermaid
flowchart LR
    Browser -->|HTTP :8080| Frontend["React + Vite (Nginx)"]
    Frontend -->|REST, cookies, CSRF| API["FastAPI :8000"]
    API -->|SQLAlchemy| PostgreSQL[("PostgreSQL :5432")]
    API -->|transaction classification| Model["scikit-learn model"]
```

The repository root is the FastAPI backend; the React application lives in `frontend/`. Docker Compose builds the API and frontend and starts a persistent PostgreSQL service. PostgreSQL is exposed only to the other Compose services.

## Technology

| Area           | Stack                                                          |
| -------------- | -------------------------------------------------------------- |
| Backend        | Python 3.14, FastAPI, SQLAlchemy, Alembic                      |
| Frontend       | React 18, Vite, React Router, Recharts                         |
| Database       | PostgreSQL in Compose; SQLite for standalone local development |
| Classification | pandas, scikit-learn                                           |
| CI             | GitHub Actions, Ruff, Pytest                                   |

## Features

- Account registration/login with secure cookies, CSRF validation, and login rate limiting.
- CSV statement import with transaction deduplication and category prediction.
- Per-user accounts, categories, transaction history, and budgets.
- Monthly spending summaries and recurring-payment detection.
- Optional synthetic demo dataset; when configured, the demo account is read-only.

## Results

| Check                     | Result                                                                                              |
| ------------------------- | --------------------------------------------------------------------------------------------------- |
| Backend tests             | 83 tests; run with `uv run pytest -v`                                                               |
| Ruff lint/format          | Enforced in GitHub Actions                                                                          |
| Frontend production build | `npm run build`                                                                                     |
| Docker Compose deployment | Configuration included; local container startup still needs verification on a running Docker daemon |
| Hosted deployment/demo    | Not deployed; no live URL or demo credentials are available                                         |

## Quick start with Docker

From the repository root:

```sh
git clone https://github.com/Sanjhanaa-Anantharaman/Personal-Finance-Tracker.git
cd Personal-Finance-Tracker
cp .env.example .env
docker compose up --build -d
```

Open the frontend at <http://localhost:8080>. The API and health check are at <http://localhost:8000> and <http://localhost:8000/health>. Compose applies Alembic migrations when the backend starts and preserves database contents in the `postgres_data` volume across container restarts. Stop the services with `docker compose down`; add `-v` only when intentionally deleting local database data.

The sample `.env` values are for local development only. Replace `SECRET_KEY` and the PostgreSQL password before sharing the environment or deploying it.

## Standalone local development

Requires Python 3.14+, `uv`, and Node.js 22+.

```sh
cp .env.example .env
uv sync --all-groups
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

In another terminal:

```sh
cd frontend
npm ci
npm run dev
```

Vite serves the frontend on <http://localhost:5173>. `VITE_API_URL` defaults to `/api`, which the Vite dev server proxies to the local API at `http://localhost:8000`. The standalone API uses the SQLite URL in `.env.example`; for production or Compose, configure PostgreSQL instead.

## Environment variables

| Variable                | Purpose                                                                    |
| ----------------------- | -------------------------------------------------------------------------- |
| `SECRET_KEY`            | JWT signing secret; use a high-entropy secret outside local development    |
| `DATABASE_URL`          | SQLAlchemy URL; Compose supplies the internal `db:5432` PostgreSQL address |
| `CORS_ORIGINS`          | Comma-separated browser origins allowed by the API                         |
| `POSTGRES_DB`           | Compose PostgreSQL database name                                           |
| `POSTGRES_USER`         | Compose PostgreSQL user                                                    |
| `POSTGRES_PASSWORD`     | Compose-only local PostgreSQL password                                     |
| `VITE_API_URL`          | API URL embedded in the frontend build                                     |
| `DEMO_ACCOUNT_EMAIL`    | Optional email that marks the seeded demo user read-only                   |
| `DEMO_ACCOUNT_PASSWORD` | One-time seed input; provide it only to the seed command, never commit it  |

`.env` is ignored by Git. `.env.example` contains local placeholders only. Do not commit credentials, real statements, or other customer financial data.

## Synthetic demo account

No public demo account is configured or deployed. To prepare a demo on an environment with its own database:

1. Set `DEMO_ACCOUNT_EMAIL` to a dedicated non-admin address in that environment.
2. Set `DEMO_ACCOUNT_PASSWORD` to a unique password for the seed operation.
3. Run migrations, then run `uv run python -m scripts.seed_demo` once.
4. Publish the credentials only after verifying the deployed app and its access controls.

The script creates synthetic transactions across four recent months, deposits, categorized spending, recurring charges, several budgets, and intentional overspending examples. It refuses to modify an existing account. The configured demo email is blocked from API write requests; regular users' records remain isolated by user ownership. Never use a personal bank statement or production admin account for a demo.

## CI

GitHub Actions runs on pushes and pull requests. It installs the Python version from `.python-version`, syncs the locked project dependencies, runs Ruff lint and format checks, and executes the backend test suite. It uses a CI-only signing secret; no production credentials are required.

Run the same checks locally:

```sh
uv sync --all-groups
uv run ruff check .
uv run ruff format --check .
uv run pytest -v
```

## API documentation

See [docs/api.md](./docs/api.md) for the current endpoint summary. Once the API is running, FastAPI's interactive documentation is available at <http://localhost:8000/docs>.

## Deployment

The deployment uses a Render Docker API, Neon Postgres, and a Vercel static frontend. Vercel forwards `/api/*` requests to the Render API so browser authentication remains same-origin.

### Backend on Render

Create a Docker web service using the repository root as the build context and `backend/Dockerfile` as the Dockerfile. Configure the service to listen on port `8000` and use `/health` as its health-check path. The image runs Alembic migrations during container startup, so a paid pre-deploy command is not required. Set `DATABASE_URL` to the Neon direct connection URL, `SECRET_KEY` to a generated secret, and `CORS_ORIGINS` to the deployed frontend origin. Do not use the local Compose database in production.

### Frontend on Vercel

Set the project root to `frontend/`, use `npm run build` with `dist` as the output directory, and set the Production environment variable `VITE_API_URL=/api`. `frontend/vercel.json` rewrites `/api/*` to the Render service URL and falls back to `index.html` for client-side routes. If the Render URL changes, update that rewrite destination and redeploy. Add the exact Vercel origin to Render's `CORS_ORIGINS`, then test `/api/health`, login, statement import, budgets, and analytics.

### Release status

The Render and Neon resources were configured outside this repository; finish the Vercel deployment and verify the live app flows before sharing it. There are no public demo credentials to publish.

## Known limitations

- The Vercel frontend deployment, screenshots, and public demo credentials have not been set up.
- `npm ci` reported two frontend dependency advisories (one moderate and one high); review and resolve them before a public launch.
- CSV import supports the application's documented bank statement formats; it is not a direct bank connection.
- Demo seeding is opt-in and must be run once against a dedicated demo database.
