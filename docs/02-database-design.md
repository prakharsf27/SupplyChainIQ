# 02 — Database Design & Data Lineage

## 1. Database Overview

- **Engine:** PostgreSQL 16 (local) / Neon Serverless PostgreSQL 18 (production)
- **ORM & Migrations:** SQLAlchemy 2.0.40 + Alembic 1.15.2 (`alembic_version` head: **`be1b0ae910f6`**)
- **Total Tables:** **25** (24 domain/application tables + `alembic_version`)
- **Local DB Size:** `381 MB` (includes historical ETL load + indexes; fits Neon's `0.5 GiB` free tier)
- **Logical Separation:**
  1. **Core Commerce (6 tables):** `customers`, `sellers`, `products`, `orders`, `order_items`, `order_payments`, `order_reviews` *(actually 7 tables — see full inventory below!)*
  2. **Analytical Gold Marts (3 tables):** `shipment_analytics`, `weekly_category_demand`, `seller_performance_daily`
  3. **Auth & Security (4 tables):** `roles`, `users`, `revoked_tokens`, `audit_logs`
  4. **ML Registry & Inference Logs (5 tables):** `model_registry`, `model_metrics`, `forecast_runs`, `demand_forecasts`, `prediction_logs`
  5. **Operational & GenAI (5 tables):** `inventory_scenarios`, `report_generations`, `pipeline_executions`, `copilot_conversations`, `copilot_messages`
  6. **Migration State (1 table):** `alembic_version`

---

## 2. Entity Relationship Diagram

```mermaid
erDiagram
    roles ||--o{ users : "role_id"
    users ||--o{ audit_logs : "user_id"
    users ||--o{ forecast_runs : "requested_by"
    users ||--o{ prediction_logs : "requested_by"
    users ||--o{ inventory_scenarios : "created_by"
    users ||--o{ report_generations : "requested_by"
    users ||--o{ pipeline_executions : "triggered_by"
    users ||--o{ copilot_conversations : "user_id"
    copilot_conversations ||--o{ copilot_messages : "conversation_id"

    customers ||--o{ orders : "customer_id"
    orders ||--o{ order_items : "order_id"
    orders ||--o{ order_payments : "order_id"
    orders ||--o{ order_reviews : "order_id"
    orders ||--|| shipment_analytics : "order_id"
    products ||--o{ order_items : "product_id"
    sellers ||--o{ order_items : "seller_id"
    sellers ||--o{ seller_performance_daily : "seller_id"

    model_registry ||--o{ model_metrics : "model_id"
    model_registry ||--o{ forecast_runs : "model_id"
    model_registry ||--o{ prediction_logs : "model_id"
    forecast_runs ||--o{ demand_forecasts : "run_id"
```

*(Note: `weekly_category_demand`, `revoked_tokens`, and `alembic_version` are standalone tables without foreign-key dependencies.)*

---

## 3. Complete Table Inventory (Live PostgreSQL Schema)

Notation: `!` = `NOT NULL`, `?` = nullable.

### 3.1 Core Commerce Tables (Silver → PostgreSQL)

| Table | Rows (Local) | Primary Key | Foreign Keys | Key Columns & Types | Indexes |
| --- | ---: | --- | --- | --- | --- |
| `customers` | `99,441` | `customer_id` | — | `customer_id:VARCHAR(64)!`, `customer_unique_id:VARCHAR(64)!`, `zip_code_prefix:VARCHAR(10)!`, `city:VARCHAR(120)!`, `state:CHAR(2)!` | `ix_customers_customer_unique_id`, `ix_customers_state`, `ix_customers_zip_code_prefix` |
| `sellers` | `3,095` | `seller_id` | — | `seller_id:VARCHAR(64)!`, `zip_code_prefix:VARCHAR(10)!`, `city:VARCHAR(120)!`, `state:CHAR(2)!` | `ix_sellers_state`, `ix_sellers_zip_code_prefix` |
| `products` | `32,951` | `product_id` | — | `product_id:VARCHAR(64)!`, `category_name_pt:VARCHAR(120)!`, `category_name_en:VARCHAR(120)!`, `name_length:INT?`, `description_length:INT?`, `photos_qty:INT?`, `weight_g:INT?`, `length_cm:INT?`, `height_cm:INT?`, `width_cm:INT?` | `ix_products_category_name_en` |
| `orders` | `99,252` | `order_id` | `customer_id → customers.customer_id` | `order_id:VARCHAR(64)!`, `customer_id:VARCHAR(64)!`, `order_status:VARCHAR(32)!`, `purchase_ts:TIMESTAMPTZ!`, `approved_at:TIMESTAMPTZ?`, `delivered_carrier_ts:TIMESTAMPTZ?`, `delivered_customer_ts:TIMESTAMPTZ?`, `estimated_delivery_ts:TIMESTAMPTZ?` | `ix_orders_customer_id`, `ix_orders_order_status`, `ix_orders_purchase_ts` |
| `order_items` | `112,413` | `(order_id, order_item_id)` | `order_id → orders`, `product_id → products`, `seller_id → sellers` | `order_id:VARCHAR(64)!`, `order_item_id:INT!`, `product_id:VARCHAR(64)!`, `seller_id:VARCHAR(64)!`, `shipping_limit_ts:TIMESTAMPTZ!`, `price:NUMERIC(12,2)!`, `freight_value:NUMERIC(12,2)!` | `ix_order_items_product_id`, `ix_order_items_seller_id` |
| `order_payments` | `103,692` | `(order_id, payment_sequential)` | `order_id → orders` | `order_id:VARCHAR(64)!`, `payment_sequential:INT!`, `payment_type:VARCHAR(32)!`, `payment_installments:INT!`, `payment_value:NUMERIC(12,2)!` | `ix_order_payments_payment_type` |
| `order_reviews` | `99,036` | `(review_id, order_id)` | `order_id → orders` | `review_id:VARCHAR(64)!`, `order_id:VARCHAR(64)!`, `review_score:SMALLINT!`, `review_comment_title:VARCHAR(255)?`, `review_comment_message:TEXT?`, `review_creation_ts:TIMESTAMPTZ!`, `review_answer_ts:TIMESTAMPTZ?` | `ix_order_reviews_order_id`, `ix_order_reviews_score` |

### 3.2 Gold Analytical Marts

| Table | Rows (Local) | Primary Key | Foreign Keys | Key Columns & Types | Indexes |
| --- | ---: | --- | --- | --- | --- |
| `shipment_analytics` | `99,252` | `order_id` | `order_id → orders` | `order_id:VARCHAR(64)!`, `customer_id:VARCHAR(64)!`, `customer_state:CHAR(2)!`, `primary_seller_state:CHAR(2)?`, `primary_category_en:VARCHAR(120)!`, `order_status:VARCHAR(32)!`, `purchase_ts:TIMESTAMPTZ!`, `delivered_customer_ts:TIMESTAMPTZ?`, `estimated_delivery_ts:TIMESTAMPTZ?`, `delivery_days:NUMERIC(10,2)?`, `estimated_days:NUMERIC(10,2)?`, `delay_days:NUMERIC(10,2)?`, `is_delayed:BOOL?`, `item_count:INT!`, `total_order_value:NUMERIC(12,2)!`, `total_freight_value:NUMERIC(12,2)!`, `avg_review_score:NUMERIC(4,2)?` | `customer_id`, `customer_state`, `delay_days`, `is_delayed`, `order_status`, `primary_category_en`, `primary_seller_state`, `purchase_ts` |
| `weekly_category_demand` | `4,482` | `(week_start_date, category_name_en)` | — | `week_start_date:DATE!`, `category_name_en:VARCHAR(120)!`, `order_count:INT!`, `item_quantity:INT!`, `gross_revenue:NUMERIC(14,2)!`, `total_freight:NUMERIC(14,2)!`, `avg_item_price:NUMERIC(12,2)!` | `ix_weekly_category_demand_cat_week(category_name_en, week_start_date)` |
| `seller_performance_daily` | `69,273` | `(seller_id, metric_date)` | `seller_id → sellers` | `seller_id:VARCHAR(64)!`, `metric_date:DATE!`, `seller_state:CHAR(2)!`, `total_orders:INT!`, `delivered_orders:INT!`, `delayed_orders:INT!`, `cancelled_orders:INT!`, `gross_sales:NUMERIC(14,2)!`, `avg_delivery_days:NUMERIC(10,2)?`, `avg_review_score:NUMERIC(4,2)?`, `reliability_score:NUMERIC(5,2)?` | `ix_seller_perf_date(metric_date)`, `ix_seller_performance_daily_seller_state(seller_state)` |

> **Data nuance verified in DB:** Canceled orders with zero order items store `primary_category_en = 'unknown'` (`2,188` orders total), `primary_seller_state = NULL`, `item_count = 0`, `total_order_value = 0.00`, and null timestamps/durations. The UI renders these transparently as **`N/A`** / **`Not delivered`**.

### 3.3 Authentication, RBAC & Audit Tables

| Table | Rows (Local) | Primary Key | Foreign Keys | Key Columns & Types | Indexes |
| --- | ---: | --- | --- | --- | --- |
| `roles` | `6` | `id` | — | `id:INT!`, `name:VARCHAR(50)!`, `description:VARCHAR(255)!` | `ix_roles_name(UNIQUE)` |
| `users` | `2` | `id` | `role_id → roles.id` | `id:UUID!`, `email:VARCHAR(255)!`, `full_name:VARCHAR(150)!`, `password_hash:VARCHAR(255)!`, `role_id:INT!`, `is_active:BOOL!`, `created_at:TIMESTAMPTZ!` | `ix_users_email(UNIQUE)` |
| `revoked_tokens` | `0` | `jti` | — | `jti:VARCHAR(64)!`, `expires_at:TIMESTAMPTZ!`, `revoked_at:TIMESTAMPTZ!` | `ix_revoked_tokens_expires_at` |
| `audit_logs` | `6` | `id` | `user_id → users.id` | `id:UUID!`, `user_id:UUID?`, `action:VARCHAR(100)!`, `resource:VARCHAR(160)!`, `request_id:VARCHAR(64)?`, `details:JSONB?`, `created_at:TIMESTAMPTZ!` | `action`, `created_at`, `user_id` |

*(Why `roles` has `6` rows: 3 Phase 2 seed names + 3 canonical names `admin`, `analyst`, `viewer`, unified cleanly by `ROLE_ALIASES` in `backend/app/core/security.py`.)*

### 3.4 ML Registry, Forecasts & Prediction Logs

| Table | Rows (Local) | Primary Key | Foreign Keys | Key Columns & Types | Indexes |
| --- | ---: | --- | --- | --- | --- |
| `model_registry` | `2` | `id` | — | `id:UUID!`, `model_name:VARCHAR(120)!`, `task_type:VARCHAR(64)!`, `algorithm:VARCHAR(64)!`, `version:VARCHAR(32)!`, `is_active:BOOL!`, `metadata_json:JSONB?`, `trained_at:TIMESTAMPTZ!`, `created_at:TIMESTAMPTZ!` | `model_name`, `(model_name, version) UNIQUE`, `task_type` |
| `model_metrics` | `103` | `id` | `model_id → model_registry.id` | `id:UUID!`, `model_id:UUID!`, `split_name:VARCHAR(40)!`, `metric_name:VARCHAR(80)!`, `metric_value:NUMERIC(14,6)!`, `metadata_json:JSONB?`, `logged_at:TIMESTAMPTZ!` | `model_id`, `(model_id, split_name, metric_name)` |
| `forecast_runs` | `3` | `id` | `requested_by → users.id`, `model_id → model_registry.id` | `id:UUID!`, `requested_by:UUID?`, `model_id:UUID?`, `horizon_label:VARCHAR(16)!`, `horizon_weeks:INT!`, `category_filter:VARCHAR(120)?`, `total_predicted_units:NUMERIC(14,2)!`, `created_at:TIMESTAMPTZ!` | `created_at`, `requested_by` |
| `demand_forecasts` | `322` | `id` | `run_id → forecast_runs.id` | `id:UUID!`, `run_id:UUID!`, `category_name_en:VARCHAR(120)!`, `week_start_date:DATE!`, `horizon_step:INT!`, `predicted_qty:NUMERIC(12,2)!`, `lower_80/upper_80/lower_95/upper_95:NUMERIC(12,2)!` | `category_name_en`, `(category_name_en, week_start_date)`, `run_id` |
| `prediction_logs` | `2` | `id` | `requested_by → users.id`, `model_id → model_registry.id` | `id:UUID!`, `order_id:VARCHAR(64)?`, `requested_by:UUID?`, `model_id:UUID?`, `model_version:VARCHAR(64)!`, `delay_probability:NUMERIC(6,4)!`, `risk_level:VARCHAR(16)!`, `input_snapshot:JSONB?`, `shap_top_factors:JSONB?`, `created_at:TIMESTAMPTZ!` | `created_at`, `order_id`, `requested_by`, `risk_level` |

### 3.5 Operational, Pipeline & GenAI Tables

| Table | Rows (Local) | Primary Key | Foreign Keys | Key Columns & Types | Indexes |
| --- | ---: | --- | --- | --- | --- |
| `inventory_scenarios` | `2` | `id` | `created_by → users.id` | `id:UUID!`, `created_by:UUID?`, `scenario_name:VARCHAR(150)!`, `category_name_en:VARCHAR(120)?`, `is_simulated:BOOL!`, `current_stock:NUMERIC(12,2)!`, `avg_daily_demand:NUMERIC(12,4)!`, `forecasted_demand_period:NUMERIC(12,2)?`, `lead_time_days:INT!`, `safety_stock_days:INT!`, `planning_period_days:INT!`, `lead_time_demand/safety_stock_qty/reorder_point/target_inventory/suggested_replenishment_qty/projected_remaining_inventory:NUMERIC(12,2)!`, `estimated_stockout_risk:NUMERIC(6,4)!`, `risk_band:VARCHAR(16)!`, `created_at:TIMESTAMPTZ!`, `updated_at:TIMESTAMPTZ!` | `category_name_en`, `created_by` |
| `report_generations` | `0` | `id` | `requested_by → users.id` | `id:UUID!`, `requested_by:UUID?`, `report_type:VARCHAR(64)!`, `format:VARCHAR(16)!`, `filename:VARCHAR(255)!`, `filters:JSONB?`, `row_count:INT!`, `created_at:TIMESTAMPTZ!` | `created_at`, `report_type`, `requested_by` |
| `pipeline_executions` | `3` | `id` | `triggered_by → users.id` | `id:UUID!`, `pipeline_name:VARCHAR(120)!`, `layer:VARCHAR(40)!`, `status:VARCHAR(32)!`, `triggered_by:UUID?`, `records_processed:INT!`, `records_rejected:INT!`, `quality_summary:JSONB?`, `error_message:TEXT?`, `started_at:TIMESTAMPTZ!`, `finished_at:TIMESTAMPTZ?` | `(pipeline_name, started_at)`, `status` |
| `copilot_conversations` | `1` | `id` | `user_id → users.id` | `id:UUID!`, `user_id:UUID!`, `title:VARCHAR(200)!`, `created_at:TIMESTAMPTZ!`, `updated_at:TIMESTAMPTZ!` | `(user_id, updated_at)`, `user_id` |
| `copilot_messages` | `2` | `id` | `conversation_id → copilot_conversations.id` | `id:UUID!`, `conversation_id:UUID!`, `role:VARCHAR(24)!`, `content:TEXT!`, `tool_sources:JSONB?`, `provider:VARCHAR(40)!`, `model_name:VARCHAR(100)?`, `response_metadata:JSONB?`, `created_at:TIMESTAMPTZ!` | `conversation_id` |
| `alembic_version` | `1` | `version_num` | — | `version_num:VARCHAR(32)!` (`be1b0ae910f6`) | — |

---

## 4. Data Lineage (Medallion Architecture)

```text
data/raw/*.csv (9 Olist CSVs — 1,550,922 raw rows)
    │
    ▼  [Bronze Layer: immutable copy + SHA-256 checksum + manifest]
data/bronze/
    │
    ▼  [Silver Layer: dedupe, type parse, null handling, FK check, quarantine 837 invalid rows]
data/silver/*.parquet (568,962 retained rows; geo collapsed from 1,000,163 rows)
    │
    ├──► PostgreSQL Core Tables (customers, sellers, products, orders, order_items, order_payments, order_reviews)
    │
    ▼  [Gold Layer: dimensional joins, aggregations, pre-outcome ML features]
data/gold/
    ├── shipment_analytics.parquet        ──► PostgreSQL shipment_analytics (99,252 rows)
    ├── weekly_category_demand.parquet    ──► PostgreSQL weekly_category_demand (4,482 rows)
    ├── seller_performance_daily.parquet  ──► PostgreSQL seller_performance_daily (69,273 rows)
    ├── ml_features_delivery.parquet      ──► Delivery ML training (96,282 × 30)
    ├── ml_features_demand.parquet        ──► Demand ML training (7,844 × 18; 104 complete weeks retained)
    └── data_quality_report.json          ──► Tracked in Git & served at /api/v1/pipeline/quality-report
```

**Data Quality Verification (`data/gold/data_quality_report.json`, generated `2026-12-21T17:36:56Z`):**
- Overall status: **`PASSED` (`35/35` checks, `0` failed)**.
- Categories verified: `missing_required_fields`, `duplicate_keys`, `invalid_timestamps`, `invalid_numeric_values`, `foreign_key_integrity`, `impossible_delivery_timelines`, `record_count_consistency`, and `ml_leakage_guard`.

---

## 5. Indexing, Query Optimization & Connection Pooling

- **Single-pass pagination (`analytics_service.list_sellers`):** Replaced a double scan over `seller_performance_daily` (`COUNT(*)` + `LIMIT/OFFSET`) with `func.count().over().label("_total_count")`, maintaining exact `total=3090` while eliminating the extra aggregation pass (`195–205 ms` → `178.68 ms` warm).
- **Bounded read-only TTL cache (`analytics_service.py`):** Thread-safe, 64-entry, 300-second TTL cache strictly for immutable historical Olist aggregations (`get_dashboard_summary` and `get_seller_geo_stats`), reducing repeat latencies from `109–165 ms` → **`0.00 ms`** locally (and eliminating Neon round-trips). Mutable tables are never cached.
- **Render + Neon Connection Pooling (`backend/app/db/session.py`):**
  - `pool_pre_ping=True` — validates stale sockets before use.
  - `pool_size=3`, `max_overflow=5` — memory-safe for Render's 512 MiB single-worker container.
  - `pool_recycle=240` — recycles idle connections **before** Neon's ~5-minute serverless scale-to-zero close.
  - `connect_timeout=10`, `pool_timeout=15` — tolerates Neon cold-start wake-ups without premature `503`s.
- **Decimal precision:** All currency, prices, demand quantities, and scores use PostgreSQL `NUMERIC` (never floating-point columns).
- **Flexible metadata:** `JSONB` is used selectively for audit details, SHAP factors, pipeline quality summaries, report filters, and Copilot metadata.
