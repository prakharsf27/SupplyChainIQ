# SupplyChainIQ — Frontend-to-Backend API Integration Map

Base URL: `import.meta.env.VITE_API_BASE_URL` (default `http://localhost:8000/api/v1`).

| Page | Connected Endpoints |
| --- | --- |
| App Header / Settings | `GET /health` |
| Login / Register / Logout | `POST /auth/login`, `POST /auth/register`, `POST /auth/logout`, `GET /auth/me` |
| Settings (Admin) | `GET /auth/users`, `PATCH /auth/users/{user_id}` |
| Overview | `GET /dashboard/summary`, `/trends`, `/categories`, `/delivery-by-state`, `/seller-summary`, `/shipments/stats/status` |
| Demand Forecasting | `GET /forecasts/categories`, `/history`, `/history/{run_id}`, `POST /forecasts/generate` |
| Delivery Risk | `POST /predictions/delivery`, `GET /predictions/delivery/history` (`predictBatch` helper ready in `supplyChainApi.ts`) |
| Shipments | `GET /shipments`, `/{order_id}`, `/stats/status`, `/stats/by-state`, `/stats/delivery-time` |
| Sellers | `GET /sellers`, `/{seller_id}`, `/geo`, `/methodology` |
| Inventory Optimizer | `POST /inventory/simulate`, `GET /inventory/scenarios`, `DELETE /inventory/scenarios/{scenario_id}` |
| Reports | `POST /reports/generate` (`responseType: 'blob'`), `GET /reports/history` |
| Data Pipeline (Admin) | `GET /pipeline/latest`, `/runs`, `/table-counts`, `/quality-report`, `/models`, `/models/{model_id}/metrics` |
| AI Copilot | `GET /copilot/status`, `/conversations`, `/conversations/{id}/messages`, `POST /copilot/chat` |

All request/response types match `docs/backend/openapi.json` strictly. Zero mock data or static JSON fallbacks are used on production pages.
