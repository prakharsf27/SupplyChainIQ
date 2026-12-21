# SupplyChainIQ — Component & Page Structure

## Shared Components (`src/components/`)

| Component | Purpose |
| --- | --- |
| `KpiCard` | Metric display card with label, formatted value, subtext, icon, and semantic tone |
| `ChartCard` | Consistent white bordered container with title, subtitle, and optional header action |
| `StatusBadge` | Pill badge for risk levels, roles, SLA status, `SIMULATED`, and DQ PASS/FAIL |
| `LoadingSkeleton` | Accessible animated placeholder bars (`role="status"`) |
| `ErrorBanner` | Alert banner (`role="alert"`) with optional Retry trigger |
| `EmptyState` | Friendly empty-data prompt without fabricated filler rows |
| `Pagination` | Server-paginated Prev/Next controls with total record readout |
| `Modal` | Accessible detail dialog for Shipment & Seller drill-downs |
| `ProtectedRoute` | Auth redirect & RBAC role restriction screen |

## Application Pages (`src/pages/`)

1. `LoginPage.tsx` — Email/password login calling `POST /auth/login`.
2. `RegisterPage.tsx` — Self-registration defaulting to `viewer` (`POST /auth/register`).
3. `OverviewPage.tsx` — Executive KPIs, revenue/volume trends, category bar, state delay rate, status breakdown, seller snapshot, date filters, Phase 0–8 roadmap.
4. `ForecastsPage.tsx` — Weekly category forecasting (`7d=1w`, `30d=4w`, `90d=13w`), actual vs. predicted + 80% uncertainty band, category comparison, saved history.
5. `DeliveryRiskPage.tsx` — Pre-delivery shipment scorer, probability vs. Low/Medium/High badge, horizontal **SHAP** contribution chart, risk-filtered prediction history.
6. `ShipmentsPage.tsx` — Delivery time buckets, state averages, searchable/sortable/paginated table, delayed-only filter, item-level detail modal.
7. `SellersPage.tsx` — Marketplace seller geographic chart, reliability score methodology banner, filterable ranking table, insufficient-history flags, monthly trend modal.
8. `InventoryPage.tsx` — Clearly labeled **SIMULATED** optimizer, optional 30d XGBoost forecast demand feed, scenario comparison chart, save/delete CRUD.
9. `ReportsPage.tsx` — 5 report types, CSV/PDF format toggle, date/category/limit filters, binary Blob downloads preserving backend filename & MIME, history log.
10. `PipelinePage.tsx` — Admin-only ETL execution history, PostgreSQL table counts, 35/35 DQ results, registered ML models & metrics inspector.
11. `CopilotPage.tsx` — Chat UI, suggested questions, conversation history, allowlisted tools list, honest Phase 6 / HTTP `503` unavailable state.
12. `SettingsPage.tsx` — User profile, role badge, live API/DB/Bedrock status, admin user role management table.
