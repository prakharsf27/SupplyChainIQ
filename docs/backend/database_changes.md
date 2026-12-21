# SupplyChainIQ — Phase 4 Database Changes

> **Alembic Head:** `1803846f5dfc` (upgraded cleanly from Phase 2 `b31542b6bf4e`)
> **Existing ETL Data:** 100% preserved — zero tables dropped, zero rows altered.

## New Tables Added

| Table | Purpose | Key Constraints / Indexes |
| --- | --- | --- |
| `revoked_tokens` | Server-side JWT logout revocation | PK `jti`, index on `expires_at` |
| `audit_logs` | Security & action audit trail | FK `user_id → users.id` (`SET NULL`), indexes on `action`, `created_at` |
| `model_registry` | Registered ML model versions & metadata | Unique `(model_name, version)`, index on `task_type` |
| `model_metrics` | Evaluation metrics per model & split | FK `model_id → model_registry.id` (`CASCADE`) |
| `forecast_runs` | Saved demand forecast requests | FK `requested_by → users.id`, `model_id → model_registry.id` |
| `demand_forecasts` | Persisted weekly category forecast rows | FK `run_id → forecast_runs.id` (`CASCADE`), index `(category_name_en, week_start_date)` |
| `prediction_logs` | Logged delivery-delay scores & SHAP JSON | FK `requested_by → users.id`, `model_id → model_registry.id`, index on `risk_level` |
| `inventory_scenarios` | Saved **simulated** inventory scenarios | Check `is_simulated = TRUE`, non-negative stock/demand/lead-time |
| `report_generations` | CSV/PDF export audit history | FK `requested_by → users.id`, indexes on `report_type`, `created_at` |
| `copilot_conversations` | Per-user GenAI conversation threads | FK `user_id → users.id` (`CASCADE`), index `(user_id, updated_at)` |
| `copilot_messages` | Messages with `tool_sources` JSONB & provider | FK `conversation_id → copilot_conversations.id` (`CASCADE`) |

## Seeded Metadata (`scripts/seed_phase4_metadata.py`)

- Added canonical roles `admin`, `analyst`, `viewer` alongside existing Phase 2 roles (`administrator`, `operations_manager`, `business_analyst`).
- Synced Phase 3 ML registry: `supplychainiq_delivery_delay_classifier` v1 (`xgboost`) and `supplychainiq_demand_forecaster` v1 (`xgboost`), with **`103` metric rows** in `model_metrics`.
