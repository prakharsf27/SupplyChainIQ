# SupplyChainIQ — Phase 4 Backend Implementation Plan

## 1. Audit Summary

- **Database:** PostgreSQL 16.16 (`supplychainiq`), Alembic revision `b31542b6bf4e`.
  - Existing tables (reused, never dropped/altered destructively): `roles`, `users`, `customers`, `products`, `sellers`, `orders`, `order_items`, `order_payments`, `order_reviews`, `shipment_analytics`, `weekly_category_demand`, `seller_performance_daily`, `pipeline_executions`.
  - Existing `roles`: `administrator`, `operations_manager`, `business_analyst` (`0` users). We will add `admin`, `analyst`, `viewer` non-destructively and normalize aliases in RBAC dependencies (`administrator→admin`, `operations_manager→analyst`, `business_analyst→viewer`).
- **ML Artifacts Verified:**
  - `ml/artifacts/delivery/`: `xgboost` v1 (`model.joblib`, `preprocessor.joblib`, `feature_schema.json`, `metadata.json`, `metrics.json`, `shap_global.json`, `shap_samples.json`). Threshold `0.50` (`Low < 0.50`, `Medium 0.50–<0.70`, `High >= 0.70`).
  - `ml/artifacts/demand/`: `xgboost` v1 (`model.joblib`, `preprocessor.joblib`, `latest_forecasts.parquet`, `last_history.parquet`, `category_metrics.csv`, `residual_quantiles.json`, `metadata.json`, `metrics.json`). Horizons: `7d=1w`, `30d=4w`, `90d=13w`, complete weeks through `2018-08-20`.
- **SQLAlchemy Pattern:** Synchronous SQLAlchemy 2.x (`get_db` generator yielding `Session`) — preserved consistently.
- **Health Endpoints:** `/api/v1/health`, `/api/v1/health/live`, `/api/v1/health/ready` preserved untouched.

## 2. New Database Tables (Alembic Migration)

1. `revoked_tokens` — Server-side JWT logout revocation (`jti`, `expires_at`, `revoked_at`).
2. `audit_logs` — Security & action audit trail (`user_id`, `action`, `resource`, `request_id`, `details`, `created_at`).
3. `model_registry` — Registered ML model metadata (`model_name`, `task_type`, `algorithm`, `version`, `is_active`, `metadata_json`, `trained_at`).
4. `model_metrics` — Evaluation metrics per model/split (`model_id`, `split_name`, `metric_name`, `metric_value`, `metadata_json`).
5. `forecast_runs` — Saved forecast request runs (`id`, `requested_by`, `horizon_label`, `horizon_weeks`, `category_filter`, `model_id`, `total_predicted_units`, `created_at`).
6. `demand_forecasts` — Category-week forecast rows (`run_id`, `category_name_en`, `week_start_date`, `horizon_step`, `predicted_qty`, `lower_80`, `upper_80`, `lower_95`, `upper_95`).
7. `prediction_logs` — Logged delivery-delay predictions (`id`, `order_id`, `requested_by`, `model_id`, `delay_probability`, `risk_level`, `model_version`, `input_snapshot`, `shap_top_factors`, `created_at`).
8. `inventory_scenarios` — Saved **simulated** inventory scenarios (`is_simulated=TRUE` enforced).
9. `report_generations` — History of generated CSV/PDF reports (`id`, `requested_by`, `report_type`, `format`, `filename`, `filters`, `row_count`, `created_at`).
10. `copilot_conversations` & `copilot_messages` — Per-user GenAI conversation persistence with `tool_sources` and `provider` status.

## 3. Staged Implementation Order

1. **Dependencies & DB Migration:** Install `PyJWT`, `bcrypt`, `reportlab`, `email-validator`; add ORM models; generate & apply Alembic migration; seed `admin`/`analyst`/`viewer` roles + sync Phase 3 model metadata/metrics into `model_registry`/`model_metrics`.
2. **Auth, RBAC, Rate Limiting & Audit:** `/api/v1/auth` (register, login, logout, me, admin user list/role update), bcrypt password hashing, JWT with `jti` revocation, in-memory sliding-window rate limiter on auth endpoints, secure env-driven admin bootstrap script (`scripts/bootstrap_admin.py`).
3. **Dashboard & Shipment Analytics:** `/api/v1/dashboard/*` and `/api/v1/shipments/*` using real PostgreSQL queries with date/state/status filtering and pagination.
4. **ML Inference APIs:** `/api/v1/forecasts/*` (serving/saving 7d/30d/90d weekly forecasts from XGBoost artifacts) and `/api/v1/predictions/delivery/*` (single & batch scoring, strict feature-schema validation, SHAP explanations, logging to `prediction_logs`).
5. **Seller Intelligence & Inventory Simulator:** `/api/v1/sellers/*` (rankings, detail, geography, insufficient-history flags, methodology) and `/api/v1/inventory/*` (clearly labeled simulated calculations + save/list/delete scenarios).
6. **CSV & PDF Reports:** `/api/v1/reports/*` streaming real CSV and ReportLab PDF exports for all 5 report types with `report_generations` history.
7. **Admin Pipeline Monitoring:** `/api/v1/pipeline/*` and `/api/v1/models/*` (latest run, history, DQ report summary without exposing filesystem paths/secrets, model metadata & metrics).
8. **GenAI Copilot Foundation:** `/api/v1/copilot/*` (provider abstraction, allowlisted analytics tool registry, conversation persistence, honest `503` unavailable state when Bedrock is unconfigured).
9. **Comprehensive Tests & Docs:** Automated tests covering every module + real ML inference integration test, OpenAPI snapshot export, and all 7 docs under `docs/backend/`.
