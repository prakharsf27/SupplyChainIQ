# SupplyChainIQ — Database Entity-Relationship Diagram

> **Database:** PostgreSQL 16
> **Status:** Target relational schema (Phase 0 blueprint). Tables will be introduced incrementally via Alembic migrations starting in Phase 2/4.

```mermaid
erDiagram
    ROLES ||--o{ USERS : assigns
    USERS ||--o{ INVENTORY_SCENARIOS : creates
    USERS ||--o{ COPILOT_CONVERSATIONS : owns
    USERS ||--o{ PIPELINE_EXECUTIONS : triggers

    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains
    ORDERS ||--o{ ORDER_PAYMENTS : paid_by
    ORDERS ||--o{ ORDER_REVIEWS : reviewed_by
    ORDERS ||--o| SHIPMENT_ANALYTICS : analyzed_in
    ORDERS ||--o{ PREDICTION_LOGS : scored_by

    PRODUCTS ||--o{ ORDER_ITEMS : referenced_in
    SELLERS ||--o{ ORDER_ITEMS : fulfills
    SELLERS ||--o{ SELLER_PERFORMANCE_DAILY : summarized_in

    MODEL_REGISTRY ||--o{ MODEL_METRICS : evaluated_by
    MODEL_REGISTRY ||--o{ DEMAND_FORECASTS : produces
    MODEL_REGISTRY ||--o{ PREDICTION_LOGS : generates

    COPILOT_CONVERSATIONS ||--o{ COPILOT_MESSAGES : contains

    ROLES {
        int id PK
        varchar name UK
        varchar description
    }
    USERS {
        uuid id PK
        varchar email UK
        varchar full_name
        varchar password_hash
        int role_id FK
        boolean is_active
        timestamptz created_at
    }
    CUSTOMERS {
        varchar customer_id PK
        varchar customer_unique_id
        varchar zip_code_prefix
        varchar city
        char state
    }
    PRODUCTS {
        varchar product_id PK
        varchar category_name_pt
        varchar category_name_en
        int weight_g
        int length_cm
        int height_cm
        int width_cm
        int photos_qty
    }
    SELLERS {
        varchar seller_id PK
        varchar zip_code_prefix
        varchar city
        char state
    }
    ORDERS {
        varchar order_id PK
        varchar customer_id FK
        varchar order_status
        timestamptz purchase_ts
        timestamptz approved_at
        timestamptz delivered_carrier_ts
        timestamptz delivered_customer_ts
        timestamptz estimated_delivery_ts
    }
    ORDER_ITEMS {
        varchar order_id PK,FK
        int order_item_id PK
        varchar product_id FK
        varchar seller_id FK
        timestamptz shipping_limit_ts
        numeric price
        numeric freight_value
    }
    ORDER_PAYMENTS {
        varchar order_id PK,FK
        int payment_sequential PK
        varchar payment_type
        int payment_installments
        numeric payment_value
    }
    ORDER_REVIEWS {
        varchar review_id PK
        varchar order_id FK
        smallint review_score
        timestamptz review_creation_ts
        timestamptz review_answer_ts
    }
    SHIPMENT_ANALYTICS {
        varchar order_id PK,FK
        numeric delivery_days
        numeric estimated_days
        numeric delay_days
        boolean is_delayed
        numeric total_order_value
        numeric total_freight_value
        int item_count
    }
    SELLER_PERFORMANCE_DAILY {
        varchar seller_id PK,FK
        date metric_date PK
        int total_orders
        int delivered_orders
        int delayed_orders
        int cancelled_orders
        numeric avg_delivery_days
        numeric avg_review_score
        numeric reliability_score
    }
    DEMAND_FORECASTS {
        bigserial id PK
        varchar category_name_en
        date forecast_date
        int horizon_days
        numeric predicted_qty
        numeric lower_bound
        numeric upper_bound
        numeric actual_qty
        uuid model_id FK
        timestamptz generated_at
    }
    MODEL_REGISTRY {
        uuid id PK
        varchar model_name
        varchar task_type
        varchar algorithm
        varchar version
        varchar artifact_path
        boolean is_active
        timestamptz trained_at
    }
    MODEL_METRICS {
        bigserial id PK
        uuid model_id FK
        varchar split_name
        varchar metric_name
        numeric metric_value
        jsonb metadata_json
        timestamptz logged_at
    }
    PREDICTION_LOGS {
        bigserial id PK
        varchar order_id FK
        uuid model_id FK
        numeric delay_probability
        varchar risk_level
        jsonb shap_top_factors
        timestamptz predicted_at
    }
    INVENTORY_SCENARIOS {
        uuid id PK
        uuid created_by FK
        varchar scenario_name
        varchar category_name_en
        boolean is_simulated
        numeric current_inventory
        numeric avg_daily_demand
        numeric forecasted_demand
        int lead_time_days
        int safety_stock_days
        int planning_period_days
        numeric reorder_point
        numeric recommended_order_qty
        numeric stockout_risk_score
        numeric projected_remaining_qty
        timestamptz created_at
    }
    PIPELINE_EXECUTIONS {
        uuid id PK
        varchar pipeline_name
        varchar layer
        varchar status
        uuid triggered_by FK
        int records_processed
        int records_rejected
        jsonb quality_summary
        text error_message
        timestamptz started_at
        timestamptz finished_at
    }
    COPILOT_CONVERSATIONS {
        uuid id PK
        uuid user_id FK
        varchar title
        timestamptz created_at
        timestamptz updated_at
    }
    COPILOT_MESSAGES {
        bigserial id PK
        uuid conversation_id FK
        varchar role
        text content
        jsonb tool_sources
        varchar provider
        timestamptz created_at
    }
```

## Notes on Data Separation

- **Raw CSV data (`data/raw/`)** and **Silver/Gold Parquet files (`data/silver/`, `data/gold/`)** stay in object/file storage, not duplicated inside operational PostgreSQL tables.
- **`geolocation`** zip-prefix coordinates are aggregated in Silver/Gold for distance feature engineering rather than loading millions of duplicate rows into PostgreSQL.
- **`inventory_scenarios`** always stores `is_simulated = TRUE` to remain transparent that warehouse stock snapshots are not in the Olist dataset.
