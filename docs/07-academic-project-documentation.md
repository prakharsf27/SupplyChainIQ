# 07 — Academic Project Documentation (B.Tech CSE Final Year)

## Title
**SupplyChainIQ: An AI-Powered Predictive Supply Chain and Logistics Intelligence Platform**

---

## Abstract

E-commerce platforms generate high-volume transactional data across customers, orders, payments, reviews, sellers, and logistics networks, yet small and medium-sized enterprises frequently rely on reactive spreadsheets and fragmented reporting tools. **SupplyChainIQ** presents an end-to-end, full-stack predictive supply chain intelligence platform built on the real-world **Brazilian E-Commerce Public Dataset by Olist** (2016–2018; 99,252 cleaned orders across 9 relational sources). The architecture integrates an idempotent **Bronze–Silver–Gold ETL pipeline** (verified across 35/35 automated data quality checks), a normalized **PostgreSQL warehouse** (25 tables), two **XGBoost machine learning systems**—pre-delivery **shipment delay risk classification** with SHAP explainability and **weekly category demand forecasting** with empirical uncertainty intervals and leak-free offline backtesting—a **simulated inventory replenishment planner**, a **role-based FastAPI REST backend** (48 OpenAPI paths), a responsive **React/TypeScript control tower**, and a **read-only, tool-grounded Google Gemini AI Copilot**. Deployed on zero-cost cloud infrastructure (Vercel, Render, and Neon PostgreSQL), the system demonstrates disciplined software engineering, transparent model validation—including honest reporting of class imbalance, temporal shift, and baseline comparisons—and strict security controls preventing arbitrary LLM SQL execution.

---

## 1. Introduction

Modern digital commerce depends on tightly coupled fulfillment processes: accurate demand estimation, realistic delivery promises, reliable marketplace sellers, and timely inventory replenishment. When these decisions are made manually or purely retrospectively, late deliveries erode customer trust and poor stock allocation wastes working capital. SupplyChainIQ bridges **data engineering**, **applied machine learning**, **explainable AI**, and **enterprise full-stack engineering** into one coherent, deployable decision-support platform.

## 2. Problem Statement

Given multi-table historical marketplace e-commerce records lacking live warehouse snapshots or carrier telemetry, how can we engineer a secure, reproducible, and cost-conscious platform that:
1. Cleans, validates, and models transactional records without data leakage or silent corruption?
2. Forecasts category-level weekly demand across multiple operational horizons (7, 30, and 90 days) with calibrated uncertainty communication?
3. Flags high-risk shipments **prior to delivery** while explaining individual risk drivers?
4. Ranks marketplace seller reliability transparently while accounting for low sample sizes?
5. Enables natural-language analytical querying grounded strictly in verified database metrics rather than ungrounded LLM hallucinations?

## 3. Existing System vs. Proposed System

| Dimension | Typical Existing / Academic Systems | SupplyChainIQ (Proposed System) |
| --- | --- | --- |
| **Data processing** | Manual notebook cleaning; destructive overwrites | Idempotent Bronze/Silver/Gold ETL, SHA-256 manifests, quarantine layer, 35/35 automated DQ checks |
| **ML validation** | Random train/test splits; accuracy on imbalanced data; no baselines | Strictly chronological splits, anti-leakage guards, PR-AUC/WAPE, baseline comparisons, rolling-origin backtesting |
| **Explainability** | Black-box probability outputs | Live `shap.TreeExplainer` per-prediction attribution + global SHAP rankings |
| **Inventory planning** | Static or misrepresented "real" stock figures | Explicitly labeled `SIMULATED` replenishment planner coupled to ML forecasts |
| **AI assistant** | Free-form chatbot or unsafe text-to-SQL | Allowlisted read-only analytics tools (`copilot_tools.py`) + Google Gemini + owner-scoped persistence |
| **Architecture** | Single script or mocked UI dashboard | Modular FastAPI + SQLAlchemy 2 + Alembic + React 18/TS + JWT/RBAC + CI + cloud deployment |

## 4. Research Gap

Prior academic supply chain projects frequently exhibit three weaknesses: (a) **temporal leakage** (including delivery timestamps or random splits when forecasting/classifying time-ordered orders), (b) **disconnected artifacts** (trained notebooks never served via authenticated production APIs), and (c) **ungrounded LLM integration** (hallucinated metrics or unrestricted SQL execution). SupplyChainIQ directly addresses all three gaps through enforceable code-level leakage checks, compact serialized serving artifacts (`~461 KiB`), and typed read-only tool orchestration.

## 5. Objectives

1. Construct an idempotent Medallion ETL pipeline transforming all 9 Olist CSV files into Parquet marts and PostgreSQL tables.
2. Develop, compare, and serve ML models for (a) delivery delay prediction and (b) weekly category demand forecasting with MLflow tracking.
3. Implement a modular, JWT-authenticated, RBAC-protected REST API with CSV/PDF reporting and audit logging.
4. Build a responsive enterprise SaaS frontend with role-aware navigation, interactive charts, and resilient error handling.
5. Integrate a database-grounded Generative AI Copilot with strict read-only safeguards and honest unavailability states.
6. Validate end-to-end correctness through automated ETL, ML, backend, and frontend tests and deploy cleanly to free-tier cloud services.

## 6. Scope

- **In scope:** Historical Olist analytics (2016–2018), weekly demand across 74 categories, pre-delivery delay risk triage, marketplace seller scorecards, simulated inventory scenarios, CSV/PDF exports, Gemini AI Copilot, admin pipeline monitoring, zero-cost deployment.
- **Out of scope:** Live carrier/GPS feeds, real-time warehouse ERP inventory, SKU-level daily forecasting, payment processing, automated order dispatching, and multi-tenant billing.

## 7. Methodology

The project followed an **iterative, phase-gated engineering methodology** (Phases 0–8):
- **Phase 0–1:** Architecture blueprint, ER design, repository scaffolding, health probes.
- **Phase 2:** Bronze/Silver/Gold ETL, Airflow DAG, 35 DQ checks, dual-run idempotency audit.
- **Phase 3:** Feature auditing, baseline/model benchmarking, SHAP explainability, MLflow tracking.
- **Phase 4:** Relational schema expansion (Alembic), JWT + revocation, RBAC, 48-path REST API, reporting.
- **Phase 5:** React 18/TS/Tailwind enterprise UI with olive-green/gold design system.
- **Phase 6:** Google Gemini Copilot with 7 read-only tools and persistent conversations.
- **Phase 7–8:** Cloud readiness (Neon + Render + Vercel), lazy imports, chunk splitting, DB pooling/caching, offline backtesting, security hardening, and documentation.

## 8. System Design & Implementation Highlights

- **ETL (`etl/`):** 1,550,922 raw rows → 568,962 cleaned Silver rows (`837` quarantined, geolocation collapsed) → Gold Parquet & PostgreSQL (`99,252` `shipment_analytics`, `4,482` `weekly_category_demand`, `69,273` `seller_performance_daily`).
- **Backend (`backend/`):** FastAPI + SQLAlchemy 2.x + Alembic (`be1b0ae910f6`), 25 tables, `bcrypt`, HS256 JWT + `revoked_tokens`, `require_roles` RBAC, row-locked admin role guards, ReportLab PDF streaming, bounded 300s/64-entry historical cache.
- **Frontend (`frontend/`):** React 18 + TypeScript + Vite manual chunking (`index.js` `75.82 kB`), Recharts visualizations, `ErrorBoundary` + `vite:preloadError` recovery, `formatMathText()` inline LaTeX renderer, responsive olive/gold UI.
- **AI Copilot:** `google-genai` SDK (`gemini-3.5-flash-lite`), 7 typed read-only analytics tools, conversation ownership enforcement, origin tagging (`historical_olist_2016_2018`, `ml_prediction_xgboost_v1`, `simulated_inventory`, `pipeline_metadata`).

## 9. Machine Learning Methodology & Results Discussion

- **Delivery Delay Prediction (`96,282` orders, chronological `70/15/15` split):** XGBoost (`scale_pos_weight=10.065`, `best_iteration=100`) outperformed Logistic Regression and Random Forest on both validation (`ROC-AUC 0.7526`, `PR-AUC 0.1573`, `F1 0.2235`) and test (`ROC-AUC 0.6779`, `PR-AUC 0.1047`, `Precision 0.1032`, `Recall 0.2586`). Notable temporal shift was observed between validation and test due to `purchase_month` seasonality (`mean |SHAP| = 0.6139`).
- **Weekly Category Demand Forecasting (`74` categories, `104` complete weeks through `2018-08-20`):** Incomplete trailing weeks (`2018-08-27`, `2018-09-03`) were excluded. On the 3-fold 4-week rolling-origin benchmark (`888` obs), XGBoost achieved **`WAPE 0.2994`** (`MAE 6.8984`), outperforming Naive (`0.3170`), Random Forest (`0.3047`), LightGBM (`0.3076`), and Seasonal Naive 4w (`0.3980`). Across the expanded 7-cutoff offline backtest (`4,810` obs, Oct 2017–Aug 2018), pooled WAPE was **`37.67%`** vs. Naive `38.08%`, with `67.1%` empirical 80% PI coverage — honestly reflecting single-cycle Black Friday seasonality and sparse long-tail categories.

## 10. Testing

Automated verification covers all four tiers: **ETL (`7` tests)**, **ML & zero-leakage backtesting (`14` tests)**, **Backend API/RBAC/integration (`36` tests)**, and **Frontend Vitest (`9` files, `21` tests)** — totaling **`78` automated tests passing**, plus ESLint (`0` errors) and Vite production build (`2,332` modules).

## 11. Limitations

1. Dataset covers historical 2016–2018 Brazilian marketplace activity (single Black Friday cycle).
2. Missing external signals (carrier ID, weather, strikes, dispatch delay, real stock snapshots).
3. Delivery model exhibits temporal drift and low precision (`10.3%` test) under `6.6%` prevalence.
4. Demand 80% intervals under-cover (`67.1%` pooled) during regime shifts; zero-demand categories yield undefined MAPE/WAPE.
5. Free-tier hosting imposes single-worker memory (`512 MiB`) and cold-start latency constraints.

## 12. Future Enhancements

- Incorporate exogenous signals (carrier, holidays, macroeconomic/strike calendars, pricing).
- Explore conformal prediction / quantile regression forests for calibrated prediction intervals.
- Move in-memory TTL cache and rate limiter to Redis for horizontal scaling.
- Pre-aggregate `seller_performance_daily` into a PostgreSQL materialized view (`3,090` rows vs. `69,273`).
- Upgrade JWT storage to `HttpOnly; Secure` cookies with CSRF protection, MFA, and automated CVE CI scans.
- Implement full Playwright E2E and scheduled Airflow execution on cloud storage (S3/Glue/Athena).

## 13. Conclusion

SupplyChainIQ successfully delivers an integrated, production-deployed, academically rigorous supply chain intelligence platform. Rather than optimizing solely for superficial demo metrics, the project prioritizes **real data engineering, leak-free evaluation, honest reporting of model limitations, secure RBAC and AI grounding, and maintainable full-stack architecture**, demonstrating readiness for final-year B.Tech Computer Science evaluation and industry portfolio review.
