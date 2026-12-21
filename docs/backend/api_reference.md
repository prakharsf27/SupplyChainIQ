# SupplyChainIQ — API Reference (`/api/v1`)

> Full machine-readable OpenAPI 3.1 schema: [`openapi.json`](./openapi.json) (**45 paths**, Swagger UI at `/docs`).

## Public Endpoints
- `GET /api/v1/health` — Overall health + PostgreSQL `SELECT 1` latency
- `GET /api/v1/health/live` — Liveness probe
- `GET /api/v1/health/ready` — Readiness probe (`503` when DB disconnected)
- `POST /api/v1/auth/register` — Self-registration (always assigns `viewer`, rate-limited)
- `POST /api/v1/auth/login` — Email/password login returning Bearer JWT (rate-limited)

## Authenticated Endpoints (Require `Authorization: Bearer <jwt>`)

| Module | Endpoint | Roles | Notes |
| --- | --- | --- | --- |
| Auth | `POST /auth/logout` | Any auth | Revokes current token `jti` in `revoked_tokens` |
| Auth | `GET /auth/me` | Any auth | Current user profile & canonical role |
| Auth | `GET /auth/users`, `PATCH /auth/users/{user_id}` | `admin` | User listing & role/active management |
| Dashboard | `GET /dashboard/summary`, `/trends`, `/categories`, `/delivery-by-state`, `/seller-summary` | All | Date & category filters; real PostgreSQL data |
| Shipments | `GET /shipments`, `/{order_id}`, `/stats/status`, `/stats/by-state`, `/stats/delivery-time` | All | Pagination, search, `delayed_only`, sorting |
| Sellers | `GET /sellers`, `/{seller_id}`, `/geo`, `/methodology` | All | Ranked marketplace sellers + `insufficient_history` flag |
| Forecasts | `GET /forecasts/categories`, `/history`, `/history/{run_id}` | All | Weekly category forecast catalog & run history |
| Forecasts | `POST /forecasts/generate` | `admin`, `analyst` | `7d` (1w), `30d` (4w), `90d` (13w) XGBoost forecasts + intervals |
| Delivery Risk | `POST /predictions/delivery`, `/batch` | `admin`, `analyst` | Strict pre-delivery schema (`extra="forbid"`), SHAP factors |
| Delivery Risk | `GET /predictions/delivery/history` | All | Saved prediction logs filterable by `risk_level` |
| Inventory | `POST /inventory/simulate`, `DELETE /inventory/scenarios/{id}` | `admin`, `analyst` | Explicitly labeled `is_simulated: true` |
| Inventory | `GET /inventory/scenarios` | All | Saved scenario list |
| Reports | `POST /reports/generate` | `admin`, `analyst` | Real CSV & ReportLab PDF exports (5 report types) |
| Reports | `GET /reports/history` | All | Audit trail of generated exports |
| Pipeline | `GET /pipeline/latest`, `/runs`, `/table-counts`, `/quality-report` | `admin` | ETL runs, counts, DQ JSON (no filesystem paths exposed) |
| Models | `GET /models`, `/models/{model_id}/metrics` | `admin` | Registered champion metadata & 103 metric rows |
| Copilot | `GET /copilot/status`, `/conversations`, `/conversations/{id}/messages`, `POST /copilot/chat` | All | Honest `503` when Bedrock unconfigured; persists user prompt + tool context |

## Example Error Envelope
```json
{
  "error": {
    "code": "HTTP_403",
    "message": "Insufficient permissions. Required role: ['admin']",
    "request_id": "req_a1b2c3d4e5f6"
  }
}
```
