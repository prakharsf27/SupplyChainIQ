# SupplyChainIQ — Frontend Architecture (Phase 5)

## Stack & Structure

- **Core:** React 18.3.1, TypeScript 5.7.3 (strict mode), Vite 6.2.0, Tailwind CSS 3.4.17
- **Routing & Charts:** React Router DOM 6.28.2, Recharts 2.15.1, Lucide React 0.475.0
- **HTTP & Auth:** Axios 1.8.2 with centralized Bearer JWT interceptor and `401` auto-logout handler
- **Config:** `VITE_API_BASE_URL` (default `http://localhost:8000/api/v1`) — zero secrets exposed

```text
frontend/src/
├── main.tsx & App.tsx        # BrowserRouter + AuthProvider + 12 routes
├── context/AuthContext.tsx   # Persistent JWT state validated via GET /auth/me
├── layouts/AppLayout.tsx     # Dark navy sidebar, white header, breadcrumbs, API status, role badge
├── components/
│   ├── ui.tsx                # KpiCard, ChartCard, StatusBadge, LoadingSkeleton, ErrorBanner, EmptyState, Pagination, Modal
│   └── ProtectedRoute.tsx    # Auth & RBAC route guard
├── services/
│   ├── apiClient.ts          # Axios instance, Bearer interceptor, 401 handler, error extractor
│   ├── healthApi.ts          # Public health probe
│   └── supplyChainApi.ts     # All typed endpoint clients (auth, dashboard, shipments, sellers, forecasts, predictions, inventory, reports, pipeline, copilot)
├── types/
│   ├── api.ts                # Strict TypeScript interfaces matching docs/backend/openapi.json
│   └── health.ts
├── utils/formatters.ts       # Numbers, BRL currency, percentages, dates, Blob download helper
└── pages/                    # 12 connected pages (plus preserved Phase 1 SystemStatusPage)
```

## Security Model

- All protected routes redirect unauthenticated users to `/login`.
- Navigation hides admin-only links (`Data Pipeline`) and disables analyst-only mutation actions (`Generate Forecast`, `Predict`, `Run Simulation`, `Generate & Download`) for `viewer` accounts — while **backend RBAC remains the authoritative security boundary**.
- `localStorage` stores only the JWT access token (never passwords) and clears immediately on logout or HTTP `401`.
