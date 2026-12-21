# SupplyChainIQ

**An AI-Powered Predictive Supply Chain and Logistics Intelligence Platform**

> **Current Status:** Phase 0 (Architecture & Design) and Phase 1 (Repository Foundation, FastAPI Health API, React Status UI, PostgreSQL Config, Tests) are complete. ETL, ML, Bedrock Copilot, full analytics modules, and AWS deployment follow in Phases 2–8.

---

## Architecture & Documentation

- [System Architecture](docs/architecture/system_architecture.md)
- [Phased Implementation Plan](docs/architecture/implementation_plan.md)
- [REST API Design](docs/api/api_design.md)
- [Database ER Diagram](docs/database/er_diagram.md)
- [Database Design Notes](docs/database/database_design.md)

## Repository Structure

```text
SupplyChainIQ/
├── frontend/          # React 18, TypeScript, Vite, Tailwind CSS, Recharts, Vitest
├── backend/           # FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, Pytest, Ruff
├── ml/                # Feature engineering, training, evaluation, inference (Phase 3)
├── etl/               # Bronze/Silver/Gold ETL, DQ checks, Airflow DAGs (Phase 2)
├── data/              # Local raw/silver/gold directories (gitignored)
├── infra/aws/         # Terraform templates for AWS deployment (Phase 8)
├── docs/              # Architecture, API, database, data dictionary, deployment docs
├── scripts/           # Helper CLI scripts (Phase 2+)
├── tests/e2e/         # End-to-end tests (Phase 7)
├── .github/workflows/ # CI/CD pipelines (Phase 7)
├── .agents/rules/     # Project engineering conventions
├── .env.example       # Environment variable template (copy to .env)
├── docker-compose.yml # PostgreSQL 16, backend, and frontend containers
└── Makefile           # Common development commands
```

## Quick Start — Local Development (No Docker Required)

### Prerequisites
- **Python 3.11+** (or `uv` managing Python 3.11)
- **Node.js 20+** and **npm 10+**
- **PostgreSQL 16** running locally on port `5432`

### 1. Environment Configuration
```bash
cp .env.example .env
```
Update `DATABASE_URL` and `POSTGRES_*` values in `.env` to match your local PostgreSQL role/database. Never commit `.env`.

Example database initialization in local PostgreSQL:
```bash
psql -U "$USER" -d postgres -c "CREATE ROLE supplychainiq WITH LOGIN PASSWORD 'supplychainiq_local_dev';"
createdb -U "$USER" -O supplychainiq supplychainiq
```

### 2. Backend (FastAPI)
```bash
make setup-backend
make dev-backend
```
- API root: http://localhost:8000/
- OpenAPI Swagger UI: http://localhost:8000/docs
- Health check: http://localhost:8000/api/v1/health
- Liveness probe: http://localhost:8000/api/v1/health/live
- Readiness probe: http://localhost:8000/api/v1/health/ready

### 3. Frontend (React + Vite)
In a separate terminal:
```bash
make setup-frontend
make dev-frontend
```
- Web app: http://localhost:5173/

The **Overview / System Status** page calls `GET http://localhost:8000/api/v1/health` and displays live API status, PostgreSQL connectivity, `SELECT 1` latency, uptime, and raw JSON response.

---

## Quick Start — Docker Compose

When Docker Desktop (or OrbStack / Colima) is installed:
```bash
cp .env.example .env
docker compose up --build -d
```
- Frontend: http://localhost:5173/
- Backend API & docs: http://localhost:8000/docs
- PostgreSQL: `localhost:5432`

Stop services:
```bash
docker compose down
```

---

## Testing & Linting

```bash
# Backend
cd backend && .venv/bin/pytest -v
cd backend && .venv/bin/ruff check app tests

# Frontend
cd frontend && npm test -- --run
cd frontend && npm run lint
cd frontend && npm run build
```

Or using `Makefile`:
```bash
make test
make lint
make build
```

---

## Dataset Setup (Needed for Phase 2)

Do **not** commit raw CSV files to GitHub. Before starting Phase 2, download the **Brazilian E-Commerce Public Dataset by Olist** from Kaggle:

https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce

Place all 9 CSV files inside `data/raw/`.

---

## Security & Academic Integrity Notes

- `.env`, raw datasets, ML artifacts, and credentials are gitignored.
- No fabricated metrics, placeholder charts, or mock analytics are displayed in production mode.
- The **Inventory Optimizer** (Phase 4/5) is explicitly labeled as a simulation since Olist has no warehouse stock snapshots.
- **Olist sellers** are represented as marketplace sellers, not manufacturers or verified suppliers.
- The **AI Copilot** (Phase 6) uses typed, allowlisted backend tools—never unrestricted SQL—and reports an explicit unavailable state when AWS Bedrock is not configured.
