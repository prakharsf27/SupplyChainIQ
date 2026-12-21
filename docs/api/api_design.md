# SupplyChainIQ — REST API Design

> **Base Path:** `/api/v1`
> **Documentation:** OpenAPI 3.1 served at `/docs` (Swagger UI) and `/redoc` (ReDoc)
> **Status:** Phase 1 implements `/health*` endpoints only. All other route groups are planned for Phases 4 and 6.

## Conventions

- JSON responses use `snake_case` keys.
- Timestamps use ISO 8601 UTC (`2026-12-21T13:21:00Z`).
- List endpoints support pagination (`page`, `page_size`) and explicit allowlisted sorting/filtering.
- Errors follow a consistent envelope:

```json
{
  "error": {
    "code": "INTERNAL_SERVER_ERROR",
    "message": "Human-readable error description",
    "request_id": "req_01j..."
  }
}
```

## Role-Based Access Control (RBAC)

- `administrator`: Full access, user management, ETL pipeline trigger, model retraining triggers.
- `operations_manager`: Analytics, forecasts, delivery risk, inventory simulator, reports, copilot, read-only pipeline status.
- `business_analyst`: Read-only analytics, forecasts, seller intelligence, reports, copilot, read-only inventory simulation.

## Endpoint Groups

### 1. Health (Implemented — Phase 1)
| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| `GET` | `/api/v1/health` | Public | Overall status, version, environment, uptime, timestamp, DB connectivity |
| `GET` | `/api/v1/health/live` | Public | Liveness probe (process alive) |
| `GET` | `/api/v1/health/ready` | Public | Readiness probe (returns `503` if database unavailable) |

### 2. Auth — `/api/v1/auth` (Phase 4)
- `POST /login` — Exchange email + password for JWT access token.
- `POST /refresh` — Rotate/refresh JWT token.
- `GET /me` — Current authenticated user and role.
- `POST /users` — Admin-only user creation.

### 3. Executive Dashboard — `/api/v1/dashboard` (Phase 4)
- `GET /summary` — KPIs (orders, revenue, AOV, avg delivery duration, on-time %, delayed orders). Supports `start_date`, `end_date`, `category`.
- `GET /demand-trends` — Time-series order volume and revenue.
- `GET /category-performance` — Revenue, order count, delay rate by category.
- `GET /alerts` — Derived operational risk alerts.

### 4. Demand Forecasting — `/api/v1/forecasts` (Phase 4)
- `GET /categories` — Available forecastable product categories.
- `GET /?category=&horizon=30` — Historical vs predicted demand for `7`, `30`, or `90` days with uncertainty bounds.
- `GET /trends` — Categories ranked by rising/declining predicted demand.
- `POST /generate` — Admin/Manager trigger to refresh forecasts from trained artifacts.

### 5. Shipments & Delivery Risk — `/api/v1/shipments` (Phase 4)
- `GET /` — Paginated shipments filterable by `risk_level` (`low`, `medium`, `high`), `state`, `category`, `date_range`.
- `GET /{order_id}/risk` — Delay probability, risk bucket, threshold metadata, and SHAP risk factors.
- `GET /risk-summary` — Aggregate counts by risk band and state/category breakdown.

### 6. Seller Intelligence — `/api/v1/sellers` (Phase 4)
- `GET /` — Ranked marketplace sellers with reliability score, volume, delivered %, delayed %, cancelled %, avg review score.
- `GET /{seller_id}` — Detailed seller scorecard & monthly trend.
- `GET /underperforming` — Consistently underperforming sellers above volume threshold.
- `GET /methodology` — Transparent documentation of reliability score formula & weights.

### 7. Inventory Optimizer (Simulation) — `/api/v1/inventory` (Phase 4)
- `POST /simulate` — Computes lead-time demand, reorder point, EOQ/recommended order qty, stockout risk, projected remaining inventory (labeled `simulated: true`).
- `POST /scenarios` — Save a named simulation scenario.
- `GET /scenarios` — List saved scenarios for comparison.
- `DELETE /scenarios/{scenario_id}` — Delete own scenario (or admin).

### 8. AI Copilot — `/api/v1/copilot` (Phase 6)
- `GET /status` — Provider configuration status (`bedrock` | `unavailable` | `demo`).
- `POST /chat` — Send message + optional `conversation_id`; backend executes allowlisted analytics tools and returns grounded answer + tool sources used.
- `GET /conversations` — User's conversation history.
- `GET /conversations/{conversation_id}` — Full message thread with cited metrics.

### 9. Reports — `/api/v1/reports` (Phase 4)
- `GET /monthly-operations?format=csv|pdf`
- `GET /delivery-performance?format=csv|pdf`
- `GET /demand-forecast?format=csv|pdf`
- `GET /seller-comparison?format=csv|pdf`
- `GET /inventory-scenarios?format=csv|pdf`

### 10. Pipeline & Models — `/api/v1/pipeline`, `/api/v1/models` (Phase 4)
- `GET /api/v1/pipeline/runs` — Execution history, duration, record counts, DQ status.
- `GET /api/v1/pipeline/freshness` — Dataset freshness across Bronze/Silver/Gold/DB.
- `POST /api/v1/pipeline/trigger` — **Admin-only** controlled ETL run trigger.
- `GET /api/v1/models` — Registered models, training timestamps, versions.
- `GET /api/v1/models/{model_id}/metrics` — Evaluation metrics (MAE, WAPE, Precision, Recall, F1, PR-AUC, confusion matrix).
