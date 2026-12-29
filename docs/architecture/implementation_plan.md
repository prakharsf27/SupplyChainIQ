# SupplyChainIQ — Phased Implementation Plan

> **Working Principle:** Implement one verified phase at a time. Never move past a phase until code runs, tests pass, and documentation reflects actual verified results.

## Phase Overview

| Phase | Scope | Status | Exit Criteria |
| --- | --- | --- | --- |
| **Phase 0** | Project analysis, architecture, API design, ER diagram, risk register | **Complete** | Docs created and reviewed in `docs/` |
| **Phase 1** | Repository foundation, React + FastAPI scaffolds, PostgreSQL/Docker config, health API + UI, initial tests | **Complete** | Both servers run, health API confirms DB status, pytest + vitest pass |
| **Phase 2** | Olist ingestion, Bronze/Silver/Gold ETL, data quality checks, PostgreSQL load, Airflow DAG + CLI | **Complete** | Real Olist CSVs processed idempotently (Run 1 & Run 2 match), 35/35 DQ passed, reports complete |
| **Phase 3** | Demand forecasting & delivery delay ML pipelines, baseline comparison, MLflow, SHAP, artifacts | **Complete** | Real chronological metrics logged, XGBoost champions registered in MLflow, 9/9 ML tests passed |
| **Phase 4** | Full FastAPI backend: SQLAlchemy models, Alembic migrations, JWT/RBAC, all module APIs, reports | **Complete** | 45 OpenAPI paths, migration `1803846f5dfc`, 21/21 backend + 9/9 ML tests passed |
| **Phase 5** | Full React frontend: all 9 pages, Recharts visualizations, filters, pagination, role-aware views | **Complete** | 12 live API-connected pages, 9/9 frontend tests, ESLint + `tsc -b` + Vite build passed |
| **Phase 6** | Generative AI Copilot: Google Gemini provider abstraction, allowlisted analytics tools, history | **Complete** | Async `google-genai` (`gemini-3.5-flash-lite`), 7 read-only tools, Markdown UI, CRUD, tests passed |
| **Phase 7** | End-to-end integration, QA, performance checks, CI/CD GitHub Actions | **Complete** | 56/56 tests passed, lazy routes (`933→230 kB`), lazy ML (`300→143 MiB`), Vercel/Render/Neon guides |
| **Phase 8** | AWS deployment (Terraform: S3, CloudFront, ECR, ECS Fargate, RDS, Glue/Athena, CloudWatch) | Pending | Cost/permission plan approved before `terraform apply`; prod smoke tests & cleanup guide |

## Phase 0 & 1 Task Breakdown

- [x] Inspect workspace and local runtimes (Python 3.11.18 via `uv`, Node 22.14.0, npm 10.9.2, PostgreSQL 16.16, Git 2.53.0; Docker not installed locally).
- [x] Write `docs/architecture/system_architecture.md`.
- [x] Write `docs/architecture/implementation_plan.md`.
- [x] Write `docs/api/api_design.md`.
- [x] Write `docs/database/er_diagram.md` and `docs/database/database_design.md`.
- [x] Create monorepo directory structure matching Section 9 of the master prompt.
- [x] Add `.env.example`, `.gitignore`, `Makefile`, `docker-compose.yml`, and Dockerfiles.
- [x] Initialize FastAPI backend (`backend/`) with `/api/v1/health`, `/api/v1/health/live`, `/api/v1/health/ready`, structured logging, CORS, and centralized error handling.
- [x] Initialize React + TypeScript + Vite + Tailwind CSS frontend (`frontend/`) with a clean enterprise System Status foundation page calling `/api/v1/health`.
- [x] Add initial automated tests for backend (`pytest`) and frontend (`vitest`).
- [x] Run backend tests, frontend tests, lint, and production build; verify live frontend-to-backend communication.
- [x] Document setup and startup in `README.md`.

## Module-to-Phase Mapping

| Module | Data Source / Input | Backend Phase | Frontend Phase |
| --- | --- | --- | --- |
| 1. Executive Dashboard | Gold aggregates in PostgreSQL | Phase 4 | Phase 5 |
| 2. Demand Forecasting | Weekly category ML models & DB | Phase 3 & 4 | Phase 5 |
| 3. Delivery Delay Prediction | Shipment risk model + SHAP | Phase 3 & 4 | Phase 5 |
| 4. Seller Performance Intelligence | Gold seller aggregates | Phase 2 & 4 | Phase 5 |
| 5. Inventory Optimization Simulator | Forecast output + user inputs (labeled simulated) | Phase 4 | Phase 5 |
| 6. Generative AI Copilot | Amazon Bedrock + allowlisted tools | Phase 6 | Phase 6 |
| 7. Reports & Analytics | Real DB queries → CSV & PDF | Phase 4 | Phase 5 |
| 8. Data Pipeline Monitoring | `pipeline_executions` & DQ logs (Admin trigger) | Phase 2 & 4 | Phase 5 |
| 9. Settings & Access Control | Users, roles, system status | Phase 4 | Phase 5 |

## Dependencies & External Requirements

| Requirement | Needed By | Notes |
| --- | --- | --- |
| Docker Desktop / OrbStack / Colima | Optional locally; required for container builds | `docker-compose.yml` is provided; Homebrew PostgreSQL 16 works locally without Docker |
| Olist Kaggle Dataset (9 CSVs) | Phase 2 | Download manually from Kaggle into `data/raw/` (gitignored) |
| AWS Account + IAM Permissions | Phase 6 (Bedrock) & Phase 8 (Deploy) | Never commit keys; use AWS CLI profile / IAM role |
| Amazon Bedrock model access | Phase 6 | Explicit unavailable state when unconfigured |
