# 04 — API Documentation

Source of truth: Live FastAPI OpenAPI schema (`app.main:app.openapi()`), **48 paths / 50 operations** across 12 routers under `/api/v1` (plus `GET /` service metadata).

- **Local Swagger UI:** `http://localhost:8000/docs`
- **Production Base URL:** `https://supplychainiq-911v.onrender.com/api/v1`
- **Authentication:** `Authorization: Bearer <HS256_JWT>` (required on all endpoints except `GET /`, `GET /api/v1/health*`, `POST /api/v1/auth/login`, `POST /api/v1/auth/register`).
- **Standard Error Envelope (`backend/app/core/exceptions.py`):**

```json
{
  "error": {
    "code": "HTTP_403",
    "message": "Insufficient permissions. Required role: ['admin']",
    "request_id": "req_a1b2c3d4e5f60708"
  }
}
```

Validation errors (`422`) include `"code": "VALIDATION_ERROR"` and `"details"`. Every response includes an `X-Request-ID` header.

> **Version note:** Local `.env` sets `APP_VERSION=0.1.0` (reflected in local OpenAPI metadata); Render uses the default `0.2.0` from `backend/app/core/config.py`. Align `APP_VERSION` in `.env` during final cleanup.

---

## 1. Health & Probes (`backend/app/api/v1/health.py`)

| Method | Path | Auth / Roles | Response Summary |
| --- | --- | --- | --- |
| `GET` | `/` | Public | `{service, version, docs, health}` |
| `GET` | `/api/v1/health` | Public | `HealthResponse` — `status` (`healthy`/`degraded`), DB latency, `capabilities` (`bedrock_configured`, `gemini_configured`, `ai_provider`, `ai_model`, `phase`) |
| `GET` | `/api/v1/health/live` | Public | `LivenessResponse` — `{status: "alive", timestamp}` (Render `healthCheckPath`) |
| `GET` | `/api/v1/health/ready` | Public | `ReadinessResponse` — `200 ready` if `SELECT 1` succeeds, else `503 not_ready` |

---

## 2. Authentication & RBAC (`backend/app/api/v1/auth.py`)

| Method | Path | Auth / Roles | Rate Limit | Request / Response |
| --- | --- | --- | --- | --- |
| `POST` | `/api/v1/auth/register` | Public | `30/min/IP` | Req: `{email, full_name, password}` → `201 TokenResponse` *(strictly assigns `viewer` role)* |
| `POST` | `/api/v1/auth/login` | Public | `30/min/IP` | Req: `{email, password}` → `200 TokenResponse` (`401` invalid, `403` inactive) |
| `POST` | `/api/v1/auth/logout` | Any authenticated | — | Revokes current `jti` in `revoked_tokens` → `200` |
| `GET` | `/api/v1/auth/me` | Any authenticated | — | `200 UserResponse` (`id`, `email`, `full_name`, `role`, `is_active`, `created_at`) |
| `GET` | `/api/v1/auth/users` | `admin` | — | `200 list[UserResponse]` |
| `PATCH` | `/api/v1/auth/users/{user_id}` | `admin` | — | Req: `{role: "admin"\|"analyst"\|"viewer", is_active?: bool}` → `200 UserResponse`. Blocks self-change/deactivation (`403`) and last active admin removal (`409`, row-locked). Writes `audit_logs`. |

---

## 3. Executive Dashboard (`backend/app/api/v1/dashboard.py`)

All endpoints require `admin`, `analyst`, or `viewer`.

| Method | Path | Query Params | Caching | Description |
| --- | --- | --- | --- | --- |
| `GET` | `/api/v1/dashboard/summary` | `start_date`, `end_date`, `category` | TTL `300s` | Total/delivered/delayed/on-time/cancelled orders, revenue, AOV, avg delivery days, active sellers/categories, `date_range` |
| `GET` | `/api/v1/dashboard/trends` | `start_date`, `end_date`, `category`, `granularity` (`week`\|`month`) | — | Time-series orders, item quantities, gross revenue |
| `GET` | `/api/v1/dashboard/categories` | `start_date`, `end_date`, `limit` (`1..100`) | — | Category volume, revenue, delay rate |
| `GET` | `/api/v1/dashboard/delivery-by-state` | `start_date`, `end_date` | — | State-level delivery days & delay rates |
| `GET` | `/api/v1/dashboard/seller-summary` | `top_n` (`1..50`), `min_orders` | — | Top/bottom marketplace sellers summary |

---

## 4. Demand Forecasting & Backtesting (`backend/app/api/v1/forecasts.py`)

| Method | Path | Auth / Roles | Params / Body | Description |
| --- | --- | --- | --- | --- |
| `GET` | `/api/v1/forecasts/categories` | `admin`, `analyst`, `viewer` | — | 74 supported English category slugs |
| `GET` | `/api/v1/forecasts/history` | `admin`, `analyst`, `viewer` | `limit` (`1..200`) | Persisted `forecast_runs` summaries |
| `GET` | `/api/v1/forecasts/history/{run_id}` | `admin`, `analyst`, `viewer` | `run_id` (UUID) | Detailed weekly rows for a saved run (`404` if missing) |
| `POST` | `/api/v1/forecasts/generate` | `admin`, `analyst` | `{horizon: "7d"\|"30d"\|"90d", categories?: string[], persist?: bool}` | Serves weekly XGBoost forecasts (`1w`/`4w`/`13w`) + 80%/95% bounds; optionally persists to PostgreSQL |
| `GET` | `/api/v1/forecasts/backtest/options` | `admin`, `analyst`, `viewer` | — | Valid complete cutoffs, categories, horizons, dataset span, excluded partial weeks, pooled & champion reference metrics |
| `GET` | `/api/v1/forecasts/backtest` | `admin`, `analyst`, `viewer` | `cutoff_date*`, `horizon`, `category`, `eval_weeks` (`1..13`) | Precomputed zero-leakage evaluation metrics (WAPE, MAE, RMSE, zero-safe MAPE, Bias, derived score, 80% coverage, naive baseline) + weekly series (`422` if horizon exceeds `2018-08-20`) |

---

## 5. Delivery Delay Prediction (`backend/app/api/v1/predictions.py`)

| Method | Path | Auth / Roles | Body / Params | Description |
| --- | --- | --- | --- | --- |
| `POST` | `/api/v1/predictions/delivery` | `admin`, `analyst` | 26 strictly pre-delivery features + `include_shap` (`bool`) | Returns `delay_probability`, `risk_level` (`Low`/`Medium`/`High`), `is_flagged_delayed`, `model_version`, optional live `shap_top_factors`; logs to `prediction_logs` |
| `POST` | `/api/v1/predictions/delivery/batch` | `admin`, `analyst` | `{orders: [...]}` | Batch pre-delivery scoring |
| `GET` | `/api/v1/predictions/delivery/history` | `admin`, `analyst`, `viewer` | `limit`, `risk_level` | Historical prediction logs |

---

## 6. Shipment Analytics (`backend/app/api/v1/shipments.py`)

All endpoints require `admin`, `analyst`, or `viewer`.

| Method | Path | Query Params | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/shipments` | `page`, `page_size` (`1..200`), `start_date`, `end_date`, `category`, `state` (2-char), `order_status`, `delayed_only`, `search`, `sort_by`, `sort_dir` | Paginated `shipment_analytics` list |
| `GET` | `/api/v1/shipments/stats/status` | — | Order counts & % by status |
| `GET` | `/api/v1/shipments/stats/by-state` | `start_date`, `end_date` | Delivery metrics by customer state |
| `GET` | `/api/v1/shipments/stats/delivery-time` | — | Duration histogram buckets |
| `GET` | `/api/v1/shipments/{order_id}` | `order_id` | Full shipment detail + `items` + `payments` (`404` if missing) |

---

## 7. Seller Intelligence (`backend/app/api/v1/sellers.py`)

All endpoints require `admin`, `analyst`, or `viewer`.

| Method | Path | Query Params | Caching | Description |
| --- | --- | --- | --- | --- |
| `GET` | `/api/v1/sellers` | `page`, `page_size`, `state`, `min_orders`, `sort_by`, `sort_dir` | Single-pass window `COUNT(*)` | Ranked marketplace sellers + `insufficient_history` flag |
| `GET` | `/api/v1/sellers/geo` | — | TTL `300s` | Seller counts, orders, delay rates, sales by state |
| `GET` | `/api/v1/sellers/methodology` | — | — | Transparent reliability score weights (`45/30/25`) & minimum history threshold (`10`) |
| `GET` | `/api/v1/sellers/{seller_id}` | `seller_id` | — | Seller scorecard + monthly performance trend |

---

## 8. Inventory Optimization Simulator (`backend/app/api/v1/inventory.py`)

| Method | Path | Auth / Roles | Body / Params | Description |
| --- | --- | --- | --- | --- |
| `POST` | `/api/v1/inventory/simulate` | `admin`, `analyst` | `scenario_name`, `category_name_en`, `current_stock`, `avg_daily_demand`, `use_forecast_demand`, `lead_time_days`, `safety_stock_days`, `planning_period_days`, `save` | Returns calculated **`SIMULATED`** reorder point, target inventory, replenishment qty, stockout risk |
| `GET` | `/api/v1/inventory/scenarios` | `admin`, `analyst`, `viewer` | `limit` | Lists saved `SIMULATED` scenarios |
| `DELETE` | `/api/v1/inventory/scenarios/{scenario_id}` | `admin`, `analyst` | `scenario_id` (UUID) | Deletes scenario (`204 No Content`) |

---

## 9. Reports & Exports (`backend/app/api/v1/reports.py`)

| Method | Path | Auth / Roles | Body / Params | Description |
| --- | --- | --- | --- | --- |
| `POST` | `/api/v1/reports/generate` | `admin`, `analyst` | `{report_type, format: "csv"\|"pdf", start_date?, end_date?, category?, limit?}` | Streams downloadable CSV (`text/csv`) or PDF (`application/pdf`, visual table capped at 60 rows) with `Content-Disposition` filename; records row in `report_generations` |
| `GET` | `/api/v1/reports/history` | `admin`, `analyst`, `viewer` | `limit` | Audit trail of generated reports |

---

## 10. Pipeline Monitoring & Model Registry

| Method | Path | Auth / Roles | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/pipeline/latest` | **`admin`** | Latest `pipeline_executions` record |
| `GET` | `/api/v1/pipeline/runs` | **`admin`** | Historical ETL runs (`limit`) |
| `GET` | `/api/v1/pipeline/table-counts` | **`admin`** | Row counts across warehouse tables |
| `GET` | `/api/v1/pipeline/quality-report` | **`admin`** | Logical content of `data/gold/data_quality_report.json` (no server paths exposed) |
| `GET` | `/api/v1/models` | Any authenticated | Registered ML models (`model_registry`) |
| `GET` | `/api/v1/models/{model_id}/metrics` | Any authenticated | Evaluation metrics (`model_metrics`) |

---

## 11. GenAI Copilot (`backend/app/api/v1/copilot.py`)

All endpoints require authentication (`admin`, `analyst`, or `viewer`). Conversations are **strictly owner-scoped** (`conversation.user_id == current.id`).

| Method | Path | Body / Params | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/copilot/status` | — | Provider status (`gemini`/`bedrock`/`unavailable`), `model_name`, allowlisted `available_tools` (never exposes API keys) |
| `GET` | `/api/v1/copilot/conversations` | — | User's conversations ordered by `updated_at DESC` |
| `POST` | `/api/v1/copilot/conversations` | `{title}` | `201` create new conversation |
| `PATCH` | `/api/v1/copilot/conversations/{conversation_id}` | `{title}` | Rename owned conversation |
| `DELETE` | `/api/v1/copilot/conversations/{conversation_id}` | — | `204` delete owned conversation + messages |
| `GET` | `/api/v1/copilot/conversations/{conversation_id}/messages` | — | Chronological message history with `response_metadata` |
| `POST` | `/api/v1/copilot/chat` | `{message, conversation_id?}` | Executes allowlisted read-only DB tools → calls Gemini → persists user + assistant messages (`503` if key unconfigured / transient Gemini overload) |
