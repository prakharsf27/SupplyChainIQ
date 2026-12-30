# 05 — Functional Validation Report

*Recorded from live executions in this repository on **2026-12-30**. Production verification is separated strictly from local verification; nothing is claimed verified without direct execution.*

---

## 1. Automated Test Suite Summary

| Suite | Command | Result | Status |
| --- | --- | --- | :---: |
| **ETL Pipeline Tests** | `PYTHONPATH=. backend/.venv/bin/pytest etl/tests/ -q` | **`7` passed** (part of 21/21 combined run) | **PASS** |
| **ML & Backtest Tests** | `PYTHONPATH=. backend/.venv/bin/pytest ml/tests/ -q` | **`14` passed** (part of 21/21 combined run; 16 third-party warnings) | **PASS** |
| **Backend API & Integration Tests** | `cd backend && .venv/bin/pytest tests/ -q` | **`36` passed** *(verified below)* | **PASS** |
| **Backend Lint (Changed Files)** | `ruff check` on Phase 8 modified files | `All checks passed!` | **PASS** |
| **Backend Lint (Full Repo)** | `cd backend && .venv/bin/ruff check app/ tests/` | `22` pre-existing `E501` line-length style warnings (101–118 chars) in Phase 4–6 files; `0` logic/security errors | **WARN** |
| **Frontend ESLint** | `cd frontend && npm run lint` | `0` errors | **PASS** |
| **Frontend Unit Tests** | `cd frontend && npx vitest run` | **`9/9` test files, `21/21` passed** | **PASS** |
| **Frontend Production Build** | `cd frontend && npm run build` | `tsc -b && vite build` succeeded (`2,332` modules) | **PASS** |

---

## 2. Module-by-Module Verification Matrix

| Module | Locally Verified | Production Verified | Evidence / Notes |
| --- | :---: | :---: | --- |
| **ETL Pipeline (Bronze/Silver/Gold + DQ)** | **PASS** | N/A *(local CLI/Airflow)* | `35/35` DQ checks passed (`data/gold/data_quality_report.json`); Run 1 & Run 2 idempotency verified; `etl/tests/` passed. |
| **PostgreSQL Schema & Migrations** | **PASS** | **DB Connected** | Local PG 16 (`381 MB`, 25 tables, Alembic `be1b0ae910f6`). Render production `/api/v1/health` reports Neon PG `connected` (`6.05 ms`). |
| **Health & Readiness Probes** | **PASS** | **PASS** | Live Render `GET /`, `/api/v1/health`, `/api/v1/health/live`, `/api/v1/health/ready` all returned `HTTP 200` with `gemini_configured: true`, `ai_model: "gemini-3.5-flash-lite"`, `phase: "Phase 8 — Production"`. |
| **Authentication & JWT Revocation** | **PASS** | **Unauth Gate PASS** | Local register/login/me/logout/revoked-token cycle verified. Render returned `HTTP 401` on all unauthenticated protected endpoints including `/forecasts/backtest/options`. |
| **RBAC & Admin User Management** | **PASS** | **Untested (no creds)** | Local tests verify `viewer` default registration, ignoring client `role` override, non-admin `403`, admin self-change `403`, last active admin `409`, and audit logging. Live prod login not executed without credentials. |
| **Executive Dashboard** | **PASS** | **Untested (no creds)** | Real PG aggregations + bounded `300s` TTL cache verified (`109–165 ms` → `0.00 ms` hit). |
| **Demand Forecasting** | **PASS** | **Untested (no creds)** | XGBoost v1 weekly artifact (`74` categories × `13` weeks) loaded in slim prod env; auto-loads latest saved run for viewers; excludes incomplete trailing weeks (`2018-08-27`, `2018-09-03`). |
| **Historical Backtesting** | **PASS** | **Pending reload check** | 7-cutoff leak-free artifacts (`78 KiB`) verified locally (`test_demand_backtest.py`, `test_backtest_api.py`) and pushed to `origin/main` in `40ba1fb`. Render `GET /forecasts/backtest/options` unauth → `401`. Authenticated live prod check pending user reload. |
| **Delivery Delay Prediction + SHAP** | **PASS** | **Untested (no creds)** | Real `model.joblib` + `preprocessor.joblib` + live `shap.TreeExplainer` verified locally & in slim-prod import test. |
| **Shipment Management** | **PASS** | **Untested (no creds)** | Pagination, search, filters, `N/A` rendering for missing/canceled fields verified locally. |
| **Seller Intelligence** | **PASS** | **Pending reload check** | Single-pass window `COUNT(*)` (`total=3090`), `300s` geo cache, reliability chart + error handling verified locally. `vercel.json` asset rewrite fix pushed in `40ba1fb`; live Vercel check pending user reload. |
| **Inventory Simulator (`SIMULATED`)** | **PASS** | **Untested (no creds)** | Calculation formulas, save/delete, duplicate warning & `SIMULATED` badges verified locally. |
| **CSV / PDF Reports** | **PASS** | **Untested (no creds)** | Backend CSV/PDF generation tests pass; historical Olist date defaults verified in `ReportsPage.tsx`. |
| **Pipeline Monitoring (Admin)** | **PASS** | **Untested (no creds)** | Admin-only RBAC (`403` for viewer/analyst), `data_quality_report.json` tracked in Git. |
| **Gemini AI Copilot** | **PASS (Phase 6 smoke)** | **Configured on Render** | Render `/api/v1/health` confirms `gemini_configured: true` & `gemini-3.5-flash-lite`. Live local smoke test passed in Phase 6 (`7,174.6 ms`); transient upstream Gemini `503` observed during one Phase 7 E2E run. |
| **Backend Dependency Consistency** | **PASS** | **PASS** | All 20 pinned packages in `backend/requirements-prod.txt` matched `backend/.venv` identically. |

---

## 3. Explicitly Untested Items (Honesty Log)

1. **Authenticated production UI/API walkthrough on live Vercel + Render:** Not executed in this session because production admin/analyst credentials and the exact Vercel deployment URL are not stored in this environment.
2. **Automated browser E2E (Playwright/Cypress) & visual screenshot diffing:** Not installed or executed.
3. **Load / concurrency stress testing:** Not executed (only single-user local query timing & Render free-tier memory measurement).
4. **Automated CVE vulnerability scan (`pip-audit`, `npm audit`):** Not executed.
5. **Fresh end-to-end Neon restore verification from `/tmp/supplychainiq-neon.dump`:** Done externally by user; live Render confirms Neon is connected (`6.05 ms` latency).

---

## 4. Issues Discovered & Status

| Issue | Severity | Status |
| --- | --- | --- |
| Backtest artifacts (`78 KiB`) were gitignored & missing on Render | High | **Fixed** (force-added & pushed in `40ba1fb`) |
| `vercel.json` catch-all rewrite served `index.html` for stale `/assets/*.js` | High | **Fixed** (negative lookahead + `immutable`/`must-revalidate` headers in `40ba1fb`) |
| `backtest_service.py` leaked local `python -m` command on `503` | Medium | **Fixed** (safe generic error + server-side log in `40ba1fb`) |
| `ForecastsPage` plotted incomplete trailing weeks (`2018-08-27`, `2018-09-03`) & didn't auto-load saved forecasts for viewers | Medium | **Fixed** |
| `CopilotPage` displayed raw inline LaTeX (`$\ge 0.70$`) | Low | **Fixed** (`formatMathText()` zero-dep converter) |
| Local `.env` `APP_VERSION=0.1.0` differs from `config.py` default `0.2.0` | Low | **Open (cosmetic)** |
| `22` pre-existing `E501` line-length style warnings in Phase 4–6 backend files | Low | **Open (style only)** |
