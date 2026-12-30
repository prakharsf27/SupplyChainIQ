# 08 — Viva Voce Preparation Guide (60 Project-Specific Q&A)

Every answer below is grounded strictly in the actual **SupplyChainIQ** codebase, data, models, and deployment setup.

---

## A. System Architecture & Design (Q1–Q6)

**Q1. What real-world problem does SupplyChainIQ solve?**
It converts raw multi-table e-commerce transaction data into proactive supply chain decisions—forecasting weekly category demand, flagging delayed shipments before delivery, scoring marketplace seller reliability, simulating replenishment policies, and answering operational questions via a grounded AI Copilot.

**Q2. Walk through your end-to-end data-to-decision pipeline.**
Olist CSVs → Bronze (immutable + SHA-256) → Silver (cleaned Parquet + quarantine) → Gold (dimensional marts + ML features) → PostgreSQL (25 tables) → Offline XGBoost/backtest training (`~461 KiB` serving artifacts) → FastAPI REST API (`48` paths, JWT + RBAC) → React 18 SPA → Google Gemini read-only tool Copilot.

**Q3. Why did you use a monorepo with separate `frontend/`, `backend/`, `etl/`, and `ml/` directories?**
Clear separation of concerns: offline heavy training (`mlflow`, `lightgbm`, `matplotlib`) stays isolated from the slim production serving dependencies (`backend/requirements-prod.txt`), enabling low-RAM deployment on Render free tier while sharing inference wrappers cleanly.

**Q4. Why did you pivot from AWS ECS/Bedrock to Vercel + Render + Neon + Google Gemini?**
To achieve zero-cost, live, publicly verifiable deployment for academic demonstration without incurring ongoing paid cloud bills. The AI service uses a provider abstraction (`copilot_service.py`) and AWS/Terraform templates remain documented in `infra/aws/`.

**Q5. How do you ensure zero hardcoded mock data in production dashboards?**
Every KPI, chart, table, forecast, prediction, seller scorecard, and report calls real FastAPI endpoints backed by PostgreSQL or serialized ML artifacts. Missing warehouse inventory is explicitly modeled and labeled **`SIMULATED`**.

**Q6. What happened when Seller Intelligence intermittently threw HTTP 404/MIME errors, and how did you fix it?**
`frontend/vercel.json` originally had a catch-all rewrite `/(.*) → /index.html`. After a redeploy, stale tabs requesting old lazy chunk hashes (`SellersPage-<old>.js`) received `index.html` with `HTTP 200 text/html`, causing JS MIME errors. Fix: negative lookahead excluding `/assets/*` and static extensions, `immutable` cache headers on `/assets/*`, `must-revalidate` on `/index.html`, plus `ErrorBoundary` and a one-shot `vite:preloadError` reload.

---

## B. React, TypeScript & Frontend Performance (Q7–Q12)

**Q7. Why React 18 + TypeScript + Vite instead of plain JavaScript or CRA?**
TypeScript enforces strict API contract typing (`src/types/api.ts`), Vite provides fast HMR and Rollup code splitting, and React 18 enables `React.lazy()` route splitting and clean hook-based state management.

**Q8. How did you reduce your frontend bundle size?**
Lazy-loaded all 12 route pages and configured `manualChunks` in `frontend/vite.config.ts` to split `vendor-react`, `vendor-recharts`, and `vendor-markdown`. Entry `index.js` dropped from `238.53 kB` → **`75.82 kB`** (`-68.2%`), and `CopilotPage.js` dropped from `183.94 kB` → **`15.63 kB`** (`-91.5%`).

**Q9. How does `apiClient.ts` handle Render free-tier cold starts?**
It sets a `35s` timeout and retries **only idempotent `GET` requests once** (`1.2s` backoff) on transient `502`/`503`/`504`, `ECONNABORTED`, or `ERR_NETWORK` errors, while never retrying mutations (`POST`/`PATCH`/`DELETE`) or `401`/`403`/`422`.

**Q10. How did you fix raw LaTeX like `$\ge 0.70$` appearing in Gemini Copilot replies?**
Added a zero-dependency `formatMathText()` helper in `frontend/src/utils/formatters.ts` that converts inline/display LaTeX symbols (`\ge`, `\le`, `\times`, `\text{...}`) into Unicode before passing text to `ReactMarkdown`, while preserving currency amounts (`$100`) and code spans.

**Q11. Why did you avoid installing KaTeX in the frontend?**
KaTeX adds significant JS/CSS/font bundle weight for only occasional inequality symbols in LLM prose; a ~45-line targeted converter keeps `formatters.js` at `1.77 kB` (`0.96 kB` gzip).

**Q12. How does the frontend stay synchronized if an admin changes a logged-in user's role?**
`AuthContext.tsx` exposes `refreshUser()` calling `GET /api/v1/auth/me` on window focus (throttled to 30s) and on `SettingsPage`/`AdminUsersPage` mount, updating React context permissions without forcing logout.

---

## C. FastAPI & Backend Engineering (Q13–Q18)

**Q13. Why FastAPI over Flask or Django?**
Native Pydantic v2 validation, automatic OpenAPI generation (`/docs`), dependency injection (`Depends` for DB sessions, JWT, and RBAC), strong typing, and fast Starlette/Uvicorn execution.

**Q14. Why use synchronous SQLAlchemy 2.x instead of async SQLAlchemy?**
Consistency with existing Alembic migrations, `psycopg` v3 binary driver, CPU-bound Pandas/XGBoost/SHAP calls, and simple single-worker connection pooling on Render's 512 MiB tier.

**Q15. How is error handling standardized across all 48 API paths?**
`backend/app/core/exceptions.py` catches `StarletteHTTPException`, `RequestValidationError`, and unhandled `Exception`, returning `{error: {code, message, request_id}}` with `X-Request-ID` headers while hiding stack traces and local commands.

**Q16. Why are ML libraries imported lazily in `backend/app/services/ml_service.py`?**
Importing `xgboost`, `shap`, and `scikit-learn` eagerly bloated idle API RAM to `300.2 MiB`. Lazy imports inside `@lru_cache(maxsize=1)` getters reduced idle boot RSS to **`143.1 MiB`** (and `298.2 MiB` once both models load).

**Q17. How do CSV and PDF report downloads work without corrupting files?**
`report_service.py` generates real CSV bytes or ReportLab PDF bytes (visual table capped at 60 rows for memory safety), sets exact `Content-Type` and `Content-Disposition` filenames, logs metadata in `report_generations`, and Axios downloads with `responseType: 'blob'`.

**Q18. How does backend caching avoid serving stale mutable data?**
A bounded (`64` entries, `300s` TTL) thread-safe cache in `analytics_service.py` caches **only immutable historical Olist aggregations** (`get_dashboard_summary`, `get_seller_geo_stats`) and exposes `clear_analytics_cache()`. Users, Copilot messages, scenarios, predictions, and reports are **never** cached.

---

## D. PostgreSQL & Database Design (Q19–Q24)

**Q19. How many tables exist and how are they organized?**
25 tables (Alembic head `be1b0ae910f6`): 7 core commerce (`customers`, `sellers`, `products`, `orders`, `order_items`, `order_payments`, `order_reviews`), 3 Gold marts (`shipment_analytics`, `weekly_category_demand`, `seller_performance_daily`), 4 auth/audit (`roles`, `users`, `revoked_tokens`, `audit_logs`), 5 ML (`model_registry`, `model_metrics`, `forecast_runs`, `demand_forecasts`, `prediction_logs`), 5 operational/GenAI (`inventory_scenarios`, `report_generations`, `pipeline_executions`, `copilot_conversations`, `copilot_messages`), and `alembic_version`.

**Q20. Why use `NUMERIC` instead of `FLOAT` for prices and forecasts?**
`FLOAT` introduces binary rounding errors in monetary sums (`R$15,815,887`). PostgreSQL `NUMERIC(12,2)` / `NUMERIC(14,2)` preserves exact decimal arithmetic.

**Q21. Why did `sellers.list` improve after switching to `func.count().over()`?**
Previously it ran `agg.subquery()` twice (once for `COUNT(*)`, once for `LIMIT 15`) across `69,273` daily rows. A single-pass window function computes both rows and exact total (`3,090`) in one scan (`195–205 ms` → `178.68 ms` warm).

**Q22. Why is `pool_recycle=240` important with Neon PostgreSQL?**
Neon serverless closes idle TCP connections after ~5 minutes. Recycling at `240s` plus `pool_pre_ping=True` prevents stale-connection `OperationalError` spikes.

**Q23. Why are `canceled` orders shown as `N/A` in Shipments instead of `0` or `Pending`?**
Verified in PostgreSQL: `2,188` orders store `primary_category_en = 'unknown'`, null seller state, zero items, `0.00` value, and null timestamps. Showing `N/A` and `Not delivered` avoids fabricating delivery timelines or revenue.

**Q24. Why does `roles` contain `6` rows when there are only `3` roles?**
Phase 2 seeded 3 legacy names (`administrator`, `operations_manager`, `business_analyst`); Phase 4 added canonical roles (`admin`, `analyst`, `viewer`). `ROLE_ALIASES` in `security.py` normalizes both cleanly.

---

## E. ETL & Data Engineering (Q25–Q29)

**Q25. Explain the Bronze, Silver, and Gold layers in SupplyChainIQ.**
Bronze stores immutable raw CSVs with SHA-256 checksums. Silver cleans, deduplicates, parses timestamps, validates FKs, quarantines `837` invalid rows, and writes Parquet. Gold computes analytical marts and ML feature tables (`shipment_analytics`, `weekly_category_demand`, `seller_performance_daily`, `ml_features_*.parquet`).

**Q26. How do you guarantee ETL idempotency?**
Bronze checks SHA-256 checksums; Silver/Gold overwrite deterministically by business keys; `load_postgres.py` upserts without creating duplicate primary-key groups. Verified across two full runs.

**Q27. What automated data quality checks are executed?**
35 checks across 8 categories: missing required fields, duplicate keys, invalid timestamps, invalid numerics, FK integrity, impossible delivery timelines, record count consistency, and ML leakage guards (`35/35 PASSED`).

**Q28. Why quarantine invalid records instead of dropping them silently?**
Auditability and debugging: operations and evaluators can inspect *why* `837` rows were rejected rather than discovering unexplained row-count discrepancies.

**Q29. Why support both Airflow DAGs and a standalone CLI runner?**
Airflow (`etl/dags/supplychainiq_etl_dag.py`) demonstrates enterprise orchestration with retries and task dependencies, while `etl/scripts/run_pipeline.py` keeps local development and CI fast and lightweight.

---

## F. XGBoost & Machine Learning Fundamentals (Q30–Q35)

**Q30. Why choose XGBoost as the champion for both tasks?**
It handles mixed tabular/non-linear interactions, missing values, and class imbalance (`scale_pos_weight`) effectively; it achieved the best delivery validation/test `PR-AUC` (`0.1573` / `0.1047`) and best demand 4-week `WAPE` (`0.2994`) among compared models.

**Q31. Why is `scale_pos_weight = 10.065` used for delivery delay prediction?**
The training positive rate is `9.04%` (~10:1 negative-to-positive ratio). Setting `scale_pos_weight ≈ N_neg / N_pos` prevents the classifier from predicting all-negative (`0`) to maximize raw accuracy.

**Q32. Why did you forbid SMOTE/oversampling before splitting?**
Oversampling before splitting leaks synthetic copies of validation/test observations into training, inflating metrics artificially and violating real-world deployment evaluation.

**Q33. Why use chronological splitting instead of random k-fold CV?**
Random splits leak future patterns (e.g., future seller delay rates and future seasonal trends) into training. Chronological `70/15/15` (delivery) and rolling-origin cutoffs (demand) simulate true future prediction.

**Q34. What caused the delivery model's validation-to-test drop (`ROC-AUC 0.7526 → 0.6779`)?**
Non-stationary temporal shift in 2018 Brazilian logistics: `purchase_month` was the #1 SHAP driver (`0.6139`), meaning relationships learned in 2016–April 2018 shifted during June–August 2018.

**Q35. How do you prevent `seller_prior_delay_rate` from leaking future deliveries?**
Seller historical stats are computed strictly backward-looking using only orders completed **before** each target order's timestamp; cold-start sellers receive `is_cold_start_seller = 1`.

---

## G. ML Metrics & Evaluation (Q36–Q40)

**Q36. Why is accuracy misleading for delivery delay prediction?**
Random Forest @ `0.50` got **`90.95%` accuracy** on test, yet caught only **`3.66%` (`35/955`)** of actual late deliveries! Under 6.6% prevalence, predicting almost everything "on time" looks accurate while failing the business objective.

**Q37. Why are `PR-AUC` and `Recall` prioritized over `ROC-AUC` here?**
`ROC-AUC` rewards large `TN` counts in imbalanced datasets; `PR-AUC` focuses squarely on minority-class precision vs. recall trade-offs (`XGBoost 0.1047` vs `0.0661` prevalence baseline = `~1.58×` lift).

**Q38. Why use `WAPE` instead of `MAPE` for weekly category demand?**
Olist has many intermittent/zero-demand category-weeks (`1,053` zeros across 7 backtest cutoffs). Standard `MAPE` divides by zero and explodes on small denominators (`1` vs `2` = `100%`!). `WAPE = Σ|y − ŷ| / Σ|y|` weights errors by volume and handles zeros gracefully.

**Q39. Why is `100 × (1 − WAPE)` NOT true statistical accuracy?**
Because `WAPE` is unbounded above `1.0`, the derived score can go negative on sparse categories (e.g., `fashion_sport`: `WAPE 2.82 → score -182`). It measures aggregate volume error, not the probability of exact prediction.

**Q40. What is the difference between your Phase 3 WAPE (`29.94%`) and Phase 8 pooled backtest WAPE (`37.67%`)?**
Phase 3 averaged 3 calm mid-2018 4-week folds (`888` obs). Phase 8 expanded across **7 cutoffs** (`4,810` obs), including `2017-10-23` (unseen Black Friday, `44.6%`) and `2018-08-13` (late-Aug data taper, `73.9%`). Reporting both honestly shows variance across regimes.

---

## H. Time-Series Forecasting & Backtesting (Q41–Q45)

**Q41. Why did the demand chart show a sudden drop at the end of August 2018?**
`weekly_category_demand` includes two incomplete trailing weeks: `2018-08-27` (`132` items, `31` categories, missing Sep 1–2) and `2018-09-03` (`1` item). The ML pipeline already excluded them (`DEMAND_LAST_COMPLETE_WEEK = "2018-08-20"`), and `ForecastsPage.tsx` now filters raw trend actuals to match.

**Q42. Why does the November 2018 forecast spike to `3,155.93` units?**
Olist has **one** Black Friday peak (`2017-11-20`: `3,490` units, `week_of_year = 47`). Recursive step 13 from `2018-08-20` lands on `2018-11-19` (`week_of_year = 47`), so calendar features replicate that learned seasonal surge.

**Q43. Why are backtests precomputed offline instead of retraining on Render?**
Retraining XGBoost + inner quantile estimation on every request would exhaust Render's 512 MiB RAM and cause timeouts. Precomputing 7 cutoffs produces only `78 KiB` of Parquet/JSON served in milliseconds with zero leakage.

**Q44. How are 80% prediction intervals estimated without peeking at evaluation actuals?**
Inside each cutoff's training history (`<= cutoff`), an inner 4-week holdout computes empirical `q10`/`q90` residuals `(actual - predicted)` per step; horizons beyond 4 weeks scale by `√(step / 4)`.

**Q45. Why is actual pooled 80% interval coverage `67.1%` instead of `80%`?**
Pre-cutoff 4-week residual spreads are narrower than shocks like Black Friday 2017 or the late-August 2018 drop. Conformal calibration or horizon-specific quantile models are documented future improvements.

---

## I. SHAP & MLflow (Q46–Q49)

**Q46. What does SHAP add to the Delivery Delay Prediction module?**
Global mean `|SHAP|` rankings explain what drives model risk overall (`purchase_month`, `estimated_days`, `haversine_distance_km`, `customer_state_SP`, `seller_prior_delay_rate`), while live `shap.TreeExplainer` shows *why* an individual order was flagged.

**Q47. Why use `TreeExplainer` instead of `KernelExplainer`?**
`TreeExplainer` computes exact Shapley values for gradient-boosted trees in milliseconds — orders of magnitude faster and lower memory than model-agnostic `KernelExplainer`.

**Q48. What role does MLflow play in the project?**
Tracks offline training runs, hyperparameters, dataset versions, evaluation metrics, and artifact lineage locally (`mlruns/`). Production serves only lightweight exported Joblib/Parquet/JSON files without running an MLflow server on Render.

**Q49. Why aren't MLflow logs or raw Olist CSVs committed to GitHub?**
They bloat repository size and violate clean source-control practices. Only the `~461 KiB` runtime serving artifacts and `data_quality_report.json` are force-added for Render deployment.

---

## J. Generative AI Copilot (Q50–Q54)

**Q50. Why not let Gemini write and execute SQL directly against PostgreSQL?**
Text-to-SQL exposes prompt-injection, unauthorized cross-user data reads, destructive query risks, and schema leakage. Instead, `copilot_tools.py` exposes **7 allowlisted, typed, read-only Python functions** backed by SQLAlchemy.

**Q51. How does the Copilot prevent hallucinating numbers?**
Retrieved metrics are passed as structured JSON context with explicit `data_origin` tags (`historical_olist_2016_2018`, `ml_prediction_xgboost_v1`, `simulated_inventory`, `pipeline_metadata`) and system rules forbidding fabricated metrics or claiming 2016–2018 data is live.

**Q52. How do you control free-tier Gemini token consumption?**
Conversations cap injected history at `8` messages (`COPILOT_MAX_HISTORY_MESSAGES`) and retrieved tool context at `12,000` characters (`COPILOT_MAX_CONTEXT_CHARS`), using `gemini-3.5-flash-lite`.

**Q53. What happens when `GEMINI_API_KEY` is missing or Gemini returns `503`?**
The backend returns an explicit `503` unavailable state (never fabricating a fake AI answer), and the frontend displays an honest status banner with a retry option.

**Q54. How is conversation privacy enforced between users?**
Every list/read/rename/delete/chat query filters by `conversation.user_id == current.id` derived from the verified JWT — returning `404` when another user attempts access (verified by automated test).

---

## K. Security, Deployment & Trade-offs (Q55–Q60)

**Q55. How do you prevent self-promotion or locking out the last admin?**
`POST /auth/register` ignores any client role and enforces `viewer`. `PATCH /auth/users/{id}` requires `admin` (`403`), blocks modifying your own role or deactivating yourself (`403`), and locks active user rows (`with_for_update(of=User)`) to reject removing the last active admin (`409`).

**Q56. Why is storing JWT in `localStorage` a trade-off?**
It simplifies cross-origin auth between Vercel and Render without complex third-party cookie issues, but exposes tokens to XSS. Mitigated by React auto-escaping, `nosniff`, strict CORS, and `60-min` token expiry; `HttpOnly` cookies + CSRF are the enterprise upgrade path.

**Q57. How do you ensure `GEMINI_API_KEY` and `DATABASE_URL` are never leaked?**
Stored solely in Render environment variables, ignored in `.gitignore`, absent from all `VITE_*` variables, masked from health/status payloads, and scanned pre-commit.

**Q58. How does JWT revocation work if JWTs are stateless?**
Each token embeds a unique `jti`. On `POST /auth/logout`, `jti` is persisted in `revoked_tokens`, and `get_current_user` checks membership on every authenticated request.

**Q59. Why did `backend/app/services/backtest_service.py` need a production error-message fix?**
It originally raised `"Run python -m ml.training.run_demand_backtest."`, exposing an internal command to API callers. It now logs the path server-side and returns a generic unavailable message.

**Q60. What single architectural improvement would you make first for enterprise scale?**
Replace the single-process TTL cache and rate limiter with Redis, materialize `seller_performance_daily` per seller (`3,090` rows vs `69,273`), add `HttpOnly` cookies + MFA + scheduled `revoked_tokens` cleanup, and ingest live streaming carrier/ERP inventory feeds.
