# SupplyChainIQ — Phase 5 Frontend Implementation Plan

## 1. Audit Summary

- **Existing Stack:** React 18.3.1, TypeScript 5.7.3, Vite 6.2.0, Tailwind CSS 3.4.17, React Router 6.28.2, Recharts 2.15.1, Lucide React 0.475.0, Axios 1.8.2, Vitest 3.0.7.
- **Existing Files:** `AppLayout.tsx`, `SystemStatusPage.tsx`, `ModulePlannedPage.tsx`, `apiClient.ts`, `healthApi.ts`, `types/health.ts`.
- **Visual Identity Preserved:** Dark slate-900 sidebar, white header, slate-50 workspace background, sky/blue primary accent, crisp white bordered cards, Inter typography.
- **Backend Target:** `VITE_API_BASE_URL=http://localhost:8000/api/v1` (45 verified OpenAPI paths).

## 2. Planned Route & Module Map

| Route | Component | Access | Connected APIs |
| --- | --- | --- | --- |
| `/login` | `LoginPage` | Public | `POST /auth/login` |
| `/register` | `RegisterPage` | Public | `POST /auth/register` |
| `/` | `OverviewPage` | Auth | `/dashboard/summary`, `/trends`, `/categories`, `/delivery-by-state`, `/seller-summary`, `/shipments/stats/status` |
| `/forecasts` | `ForecastsPage` | Auth (`generate`: Analyst/Admin) | `/forecasts/categories`, `/history`, `/history/{run_id}`, `POST /forecasts/generate` |
| `/delivery-risk` | `DeliveryRiskPage` | Auth (`predict`: Analyst/Admin) | `POST /predictions/delivery`, `/batch`, `GET /predictions/delivery/history` |
| `/shipments` | `ShipmentsPage` | Auth | `/shipments`, `/{order_id}`, `/stats/status`, `/stats/by-state`, `/stats/delivery-time` |
| `/sellers` | `SellersPage` | Auth | `/sellers`, `/{seller_id}`, `/geo`, `/methodology` |
| `/inventory` | `InventoryPage` | Auth (`simulate/delete`: Analyst/Admin) | `POST /inventory/simulate`, `GET /inventory/scenarios`, `DELETE /scenarios/{id}` |
| `/copilot` | `CopilotPage` | Auth | `/copilot/status`, `/conversations`, `/conversations/{id}/messages`, `POST /chat` |
| `/reports` | `ReportsPage` | Auth (`generate`: Analyst/Admin) | `POST /reports/generate` (CSV/PDF blob), `GET /reports/history` |
| `/pipeline` | `PipelinePage` | **Admin only** | `/pipeline/latest`, `/runs`, `/table-counts`, `/quality-report`, `/models`, `/models/{id}/metrics` |
| `/settings` | `SettingsPage` | Auth (`users`: Admin) | `/auth/me`, `/health`, `GET /auth/users`, `PATCH /auth/users/{id}` |

## 3. Shared Engineering Components

- `src/types/api.ts`: Strict TypeScript contracts matching `docs/backend/openapi.json`.
- `src/services/apiClient.ts`: Bearer JWT request interceptor + `401` auto-logout event + typed error extractor.
- `src/services/supplyChainApi.ts`: Single centralized module for every API endpoint.
- `src/context/AuthContext.tsx`: Persistent auth validated on boot via `GET /auth/me`.
- `src/components/ui.tsx`: `KpiCard`, `ChartCard`, `StatusBadge`, `LoadingSkeleton`, `ErrorBanner`, `EmptyState`, `Pagination`, `Modal`.
- `src/components/ProtectedRoute.tsx`: Authentication + optional role guard.
