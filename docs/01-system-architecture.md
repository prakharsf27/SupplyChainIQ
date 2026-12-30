# 01 — System Architecture

## 1. Project Overview & Problem Statement

**SupplyChainIQ** is an AI-powered predictive supply chain and logistics intelligence platform built on the **Brazilian E-Commerce Public Dataset by Olist** (historical marketplace orders covering 2016–2018; 9 raw CSV tables, ~99,252 cleaned orders).

Small and mid-sized e-commerce operations frequently suffer from:
- **Reactive logistics management** — delays are discovered only after promised delivery dates pass.
- **Blind demand planning** — category demand is erratic and seasonal (e.g., Black Friday surges), causing stockouts or overstocking.
- **Opaque seller risk** — marketplace sellers vary sharply in fulfillment reliability and customer satisfaction.
- **Fragmented BI workflows** — decision-makers must juggle raw spreadsheets, disconnected ML notebooks, and manual reports.

SupplyChainIQ unifies the full **data-to-decision lifecycle**:

```text
Olist CSV Ingestion → Bronze/Silver/Gold ETL → PostgreSQL Warehouse →
Feature Engineering → XGBoost ML Models (+ SHAP & Backtesting) →
FastAPI REST Layer (JWT + RBAC) → React Enterprise Control Tower →
Google Gemini AI Copilot (Read-Only Tool Grounding)
```

> **Dataset honesty notice:** All historical business metrics derive from Olist (2016–2018). Because Olist does not provide real warehouse inventory snapshots, the Inventory Optimizer module is explicitly labeled **`SIMULATED`**.

---

## 2. System Objectives

1. Ingest, validate, and transform raw multi-table e-commerce CSV data through an idempotent **Bronze / Silver / Gold** pipeline with automated data quality gates (`35/35` checks).
2. Forecast **weekly category-level demand** across 74 product categories for 7-day (`1w`), 30-day (`4w`), and 90-day (`13w`) horizons with empirical prediction intervals and leak-free historical backtesting.
3. Predict **pre-delivery shipment delay probability** using strictly pre-outcome features, operational risk bands (`Low`/`Medium`/`High`), and SHAP explanations.
4. Score **marketplace seller reliability** using transparent weighted metrics (on-time delivery `45%`, customer reviews `30%`, non-cancellation `25%`) while flagging low-sample sellers (`< 10` delivered orders).
5. Provide a **simulated inventory replenishment planner** integrated with forecasted demand.
6. Deliver a **database-grounded Generative AI Copilot** (Google Gemini) restricted to allowlisted read-only analytics tools — never arbitrary SQL.
7. Deploy securely on a **zero-cost cloud topology** (**Vercel** + **Render** + **Neon PostgreSQL**) with AWS/Terraform templates retained as documented future-state blueprints.

---

## 3. Technology Stack (Actual Repository Versions)

| Layer | Technologies | Key Files |
| --- | --- | --- |
| **Frontend** | React `18.3.1`, TypeScript `5.7.3`, Vite `6.2.0`, Tailwind CSS `3.4.17`, React Router `6.28.2`, Recharts `2.15.1`, Axios `1.8.2`, Lucide React `0.475.0`, `react-markdown` `^9.0.3` + `remark-gfm` `^4.0.0`, Vitest `3.0.7`, ESLint `9.21.0` | `frontend/package.json`, `frontend/vite.config.ts` |
| **Backend API** | Python `3.11+`, FastAPI `0.115.12`, Uvicorn `0.34.2`, Pydantic `2.14.4`, `pydantic-settings` `2.9.1`, SQLAlchemy `2.0.40`, Alembic `1.15.2`, `psycopg[binary]` `3.2.6`, PyJWT `2.10.1`, `bcrypt` `4.3.0`, ReportLab `4.3.1`, `email-validator` `2.2.0` | `backend/requirements-prod.txt`, `backend/app/main.py` |
| **Database** | PostgreSQL 16 (local development) / Neon Serverless PostgreSQL 18 (production) | `backend/app/db/session.py`, `backend/alembic/` |
| **Data Engineering** | Pandas `2.2.3`, NumPy `2.2.4`, PyArrow `19.0.1`, Apache Airflow DAG (`etl/dags/supplychainiq_etl_dag.py`), standalone CLI runner | `etl/scripts/run_pipeline.py`, `etl/validation/quality_checks.py` |
| **Machine Learning** | Scikit-learn `1.6.1`, XGBoost `2.1.4`, LightGBM (offline comparison only), SHAP `0.47.1`, Joblib `1.4.2`, MLflow (offline tracking only) | `ml/training/train_delivery.py`, `ml/training/train_demand.py`, `ml/training/run_demand_backtest.py` |
| **Generative AI** | Google Gemini API via `google-genai` `3.12.0` (configured model: `gemini-3.5-flash-lite`), provider abstraction retaining legacy Bedrock config fields | `backend/app/services/copilot_service.py`, `backend/app/services/copilot_tools.py` |
| **Hosting & CI** | Vercel (SPA + static edge cache), Render Free Tier (FastAPI single worker), Neon Free Tier (PostgreSQL), GitHub Actions CI | `frontend/vercel.json`, `render.yaml`, `.github/workflows/ci.yml` |

> **Stack deviation note:** The original master prompt planned Amazon Bedrock and AWS ECS/RDS/S3/CloudFront. For zero-cost academic deployment, Generative AI uses **Google Gemini (`google-genai`)** and hosting uses **Vercel + Render + Neon**; AWS/Terraform templates remain documented under `infra/aws/` and `docs/deployment/`.

---

## 4. High-Level System Architecture

```mermaid
flowchart LR
    subgraph Users["End Users (Browser)"]
        U["Admin / Analyst / Viewer"]
    end

    subgraph Edge["Frontend Hosting (Vercel)"]
        FE["React 18 + TS SPA<br/>Lazy Routes + Vendor Chunks"]
        EB["ErrorBoundary &<br/>vite:preloadError Recovery"]
    end

    subgraph API["Backend Hosting (Render Free Tier)"]
        FA["FastAPI REST API<br/>(/api/v1/*, 48 paths)"]
        MW["Request-ID, CORS,<br/>Rate Limiter & JWT/RBAC"]
        CACHE["Bounded TTL Cache<br/>(300s, 64 entries)"]
        ML["Lazy ML Serving<br/>(XGBoost v1 + SHAP + Backtest)"]
        CP["AI Copilot Service<br/>(7 Read-Only Tools)"]
    end

    subgraph Data["Data & External Services"]
        PG[("Neon PostgreSQL 18<br/>(25 tables, Alembic be1b0ae910f6)")]
        ART["Committed Serving Artifacts<br/>(ml/artifacts/*, ~461 KiB)"]
        GM["Google Gemini API<br/>(gemini-3.5-flash-lite)"]
    end

    subgraph Offline["Offline Pipelines (Local / CLI / Airflow)"]
        CSV["Olist Raw CSVs (9 files)"]
        ETL["Bronze → Silver → Gold ETL<br/>(35/35 DQ Checks)"]
        TRN["ML Training + MLflow<br/>+ Offline Backtesting"]
    end

    U --> FE --> EB
    FE -- "HTTPS + Bearer JWT" --> MW --> FA
    FA --> CACHE --> PG
    FA --> ML --> ART
    FA --> CP --> PG
    CP -- "HTTPS (GEMINI_API_KEY)" --> GM
    CSV --> ETL --> PG
    ETL --> TRN --> ART
```

---

## 5. Layer-by-Layer Architecture

### 5.1 Frontend Architecture (`frontend/`)
- **Routing & Code Splitting:** `src/App.tsx` lazy-loads all 12 pages (`LoginPage`, `RegisterPage`, `OverviewPage`, `ForecastsPage`, `DeliveryRiskPage`, `ShipmentsPage`, `SellersPage`, `InventoryPage`, `CopilotPage`, `ReportsPage`, `PipelinePage`, `SettingsPage`, `AdminUsersPage`).
- **Manual Vendor Chunking (`frontend/vite.config.ts`):** Separates `vendor-react`, `vendor-recharts`, and `vendor-markdown` into immutable long-cache chunks, cutting app entry `index.js` from `238.53 kB` → **`75.82 kB`** (`-68.2%`) and `CopilotPage.js` from `183.94 kB` → **`15.63 kB`** (`-91.5%`).
- **Vercel Asset Safety (`frontend/vercel.json`):** Negative lookahead SPA rewrite prevents missing `/assets/*.js` or `.css` requests from returning `index.html` (`200 text/html`), paired with `Cache-Control: public, max-age=31536000, immutable` on `/assets/*` and `must-revalidate` on `/index.html`.
- **Resilience:** `ErrorBoundary.tsx` + one-shot `vite:preloadError` reload (`src/main.tsx`); `apiClient.ts` applies a `35s` timeout and 1 automatic retry (`1.2s` backoff) for transient `502`/`503`/`504`, `ECONNABORTED`, or `ERR_NETWORK` on idempotent `GET` requests.
- **State & Auth:** `AuthContext.tsx` persists JWT in `localStorage` (`supplychainiq_access_token`), registers a `401` interceptor clearing sessions, and calls `refreshUser()` on window focus (throttled to `30s`) plus on `SettingsPage`/`AdminUsersPage` mounts.
- **Visual Identity:** Dark olive green (`#37441E`), gold (`#D4AF37`), slate/navy typography (`#0F172A`), light workspace surfaces (`#F8FAFC`), alternating olive/gold KPI card headers (`components/ui.tsx`), `tabular-nums`, and accessible `:focus-visible` outlines.

### 5.2 Backend Architecture (`backend/app/`)
Modular FastAPI application cleanly separated into:
- **`api/v1/`:** 12 routers wired via `router.py` exposing **48 OpenAPI paths** (`health`, `auth`, `dashboard`, `forecasts`, `predictions`, `shipments`, `sellers`, `inventory`, `reports`, `pipeline`, `models`, `copilot`).
- **`core/`:** `config.py` (typed `pydantic-settings`), `security.py` (bcrypt + HS256 JWT + role normalization), `deps.py` (`get_current_user`, `require_roles`), `rate_limit.py` (sliding-window limiter), `exceptions.py` (uniform JSON error envelope with `X-Request-ID`), `logging.py`.
- **`db/`:** `base.py` (declarative base) and `session.py` (synchronous SQLAlchemy 2.x engine tuned for Render + Neon: `pool_size=3`, `max_overflow=5`, `pool_recycle=240`, `pool_timeout=15`, `connect_timeout=10`, `pool_pre_ping=True`).
- **`models/`:** 6 modules defining 24 application/warehouse tables (`auth`, `commerce`, `analytics`, `pipeline`, `ml`, `operations`) plus `alembic_version`.
- **`schemas/`:** Pydantic v2 request/response contracts (`auth`, `health`, `analytics`, `ml`, `inventory`, `reports`, `pipeline`, `copilot`).
- **`services/`:** `analytics_service.py` (PostgreSQL queries + bounded 300s/64-entry TTL cache for immutable historical reads), `ml_service.py` (lazy ML imports keeping idle RSS low), `backtest_service.py` (read-only serving of offline backtest artifacts), `inventory_service.py`, `report_service.py` (streaming CSV + ReportLab PDF), `copilot_service.py` + `copilot_tools.py`, `audit.py`.

### 5.3 Authentication & RBAC Flow
- **Public self-registration (`POST /api/v1/auth/register`):** Always assigns least-privilege **`viewer`** role (ignoring any client-supplied role field).
- **Passwords:** Hashed with `bcrypt` (`bcrypt.gensalt()`).
- **Tokens:** HS256 JWT with unique `jti`, `sub` (UUID), `role`, `email`, `iat`, `exp` (default `60` min). `POST /api/v1/auth/logout` inserts `jti` into `revoked_tokens`.
- **Canonical Roles (`ROLE_ALIASES` maps legacy Phase 2 seed names):**

| Capability | `admin` | `analyst` | `viewer` |
| --- | :---: | :---: | :---: |
| Dashboard, Shipments, Sellers, Models | Yes | Yes | Yes |
| View Saved Forecasts & Backtesting | Yes | Yes | Yes |
| Generate Forecasts (`POST /forecasts/generate`) | Yes | Yes | **403** |
| Delivery Risk Predictions (`POST /predictions/*`) | Yes | Yes | **403** |
| Inventory Simulations (`POST/DELETE /inventory/*`) | Yes | Yes | **403** |
| Generate Reports (`POST /reports/generate`) | Yes | Yes | **403** |
| View Forecast/Report/Scenario History | Yes | Yes | Yes |
| AI Copilot (Read-Only Tools & Own Conversations) | Yes | Yes | Yes |
| Pipeline Monitoring (`/api/v1/pipeline/*`) | Yes | **403** | **403** |
| User Management (`/api/v1/auth/users*`) | Yes | **403** | **403** |

- **Role-change safeguards (`PATCH /api/v1/auth/users/{user_id}`):** Blocks self-role-change and self-deactivation (`403 Forbidden`), and blocks demoting/deactivating the last active admin (`409 Conflict`, row-locked via `with_for_update(of=User)`).

### 5.4 Request & Data Flow (End-to-End Sequence)

```mermaid
sequenceDiagram
    actor User
    participant SPA as React SPA (Vercel)
    participant API as FastAPI (Render)
    participant DB as Neon PostgreSQL
    participant ML as XGBoost / Backtest Artifacts
    participant LLM as Google Gemini API

    User->>SPA: Sign in (email, password)
    SPA->>API: POST /api/v1/auth/login
    API->>DB: Verify bcrypt hash & active status
    DB-->>API: User + canonical role
    API-->>SPA: HS256 JWT (jti, exp=60m)

    User->>SPA: Ask Copilot a business question
    SPA->>API: POST /api/v1/copilot/chat (Bearer JWT)
    API->>DB: Verify JWT not in revoked_tokens + load conversation history
    API->>DB: Execute allowlisted read-only analytics tools
    API->>ML: Optionally fetch forecast summary (if requested)
    API->>LLM: Prompt + structured tool context + system rules
    LLM-->>API: Grounded analytical answer
    API->>DB: Persist user + assistant messages & metadata
    API-->>SPA: Markdown answer + data_origins + tools_used
```

### 5.5 ETL Pipeline Architecture (`etl/`)
- **Orchestration:** Apache Airflow DAG (`etl/dags/supplychainiq_etl_dag.py`) and standalone CLI (`etl/scripts/run_pipeline.py`).
- **Medallion Layers:**
  - **Bronze (`data/bronze/`):** Immutable copies of 9 raw Olist CSVs with SHA-256 checksums, ingestion timestamps, and row counts.
  - **Silver (`data/silver/`):** Cleaned, deduplicated, type-normalized Parquet files with invalid rows quarantined (not silently dropped).
  - **Gold (`data/gold/`):** Analytics-ready tables (`shipment_analytics`, `weekly_category_demand`, `seller_performance_daily`, `ml_features_delivery.parquet`, `ml_features_demand.parquet`) plus `data_quality_report.json` (`35/35` checks passed).
- **PostgreSQL Load:** Idempotent upsert script (`etl/scripts/load_postgres.py`) recording execution metrics in `pipeline_executions`.

### 5.6 Machine Learning & AI Copilot Architecture
- **Delivery Delay Classifier (`ml/inference/delivery_predictor.py`):** Loads `model.joblib`, `preprocessor.joblib`, `metadata.json`, `feature_schema.json` lazily on first request; computes live `shap.TreeExplainer` attributions when `include_shap=true`.
- **Demand Forecaster (`ml/inference/demand_forecaster.py`):** Serves precomputed recursive weekly projections from `latest_forecasts.parquet` (`74` categories × `13` weeks) with empirical `q10`/`q90` (80%) and `q025`/`q975` (95%) intervals.
- **Demand Backtesting (`backend/app/services/backtest_service.py`):** Serves precomputed zero-leakage offline backtest artifacts (`backtest_results.parquet`, `backtest_history.parquet`, `backtest_metadata.json`, `78 KiB` total) with **zero retraining on Render**.
- **AI Copilot (`backend/app/services/copilot_service.py`):** Strict provider abstraction reading `GEMINI_API_KEY` and `GEMINI_MODEL` (`gemini-3.5-flash-lite`); enforces 7 allowlisted read-only tools (`copilot_tools.py`), per-user conversation ownership, bounded history (`8` messages) and context size (`12,000` chars).

### 5.7 Deployment Architecture (Zero-Cost Production)

```mermaid
flowchart TB
    GitHub["GitHub Repository (main)<br/>Code + 9 Serving Artifacts (~461 KiB)"]
    GitHub -- "Auto-deploy" --> Vercel["Vercel (Frontend SPA)<br/>Immutable /assets/* + Safe SPA Rewrite"]
    GitHub -- "Auto-deploy (render.yaml)" --> Render["Render Web Service (Free Tier)<br/>Python 3.11.11 · 1 Uvicorn Worker · 512 MiB RAM"]
    Render -- "psycopg v3 + SSL (pool_recycle=240s)" --> Neon[("Neon Serverless PostgreSQL 18<br/>0.5 GiB Free Tier")]
    Render -- "HTTPS (google-genai)" --> Gemini["Google Gemini API Free Tier"]
    Vercel -- "VITE_API_BASE_URL (/api/v1)" --> Render
```
