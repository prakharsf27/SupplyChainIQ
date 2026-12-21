# SupplyChainIQ — Database Design Notes

## Schema Logical Grouping

| Group | Tables | Purpose |
| --- | --- | --- |
| Identity & Access | `roles`, `users` | JWT authentication and RBAC |
| Core Commerce (Gold-loaded) | `customers`, `products`, `sellers`, `orders`, `order_items`, `order_payments`, `order_reviews` | Normalized Olist entities for relational queries |
| Precomputed Analytics | `shipment_analytics`, `seller_performance_daily` | Low-latency dashboard, seller, and reporting queries |
| ML & Forecasting | `model_registry`, `model_metrics`, `demand_forecasts`, `prediction_logs` | Model lineage, metrics, forecasts, and SHAP audit logs |
| Simulation | `inventory_scenarios` | Explicitly labeled simulated stock-planning scenarios |
| Operations & Audit | `pipeline_executions` | ETL run history, freshness, and data quality reports |
| AI Copilot | `copilot_conversations`, `copilot_messages` | Per-user conversation history with grounded tool citations |

## Key Indexing Strategy (to be applied via Alembic in Phases 2 & 4)

- `orders(purchase_ts)`, `orders(order_status)`, `orders(customer_id)`
- `order_items(product_id)`, `order_items(seller_id)`
- `shipment_analytics(is_delayed)`, `shipment_analytics(delay_days)`
- `demand_forecasts(category_name_en, horizon_days, forecast_date)`
- `prediction_logs(order_id, predicted_at DESC)`, `prediction_logs(risk_level)`
- `pipeline_executions(pipeline_name, started_at DESC)`
- `copilot_conversations(user_id, updated_at DESC)`

## Integrity Constraints

- Foreign keys enforce relationships across `orders`, `order_items`, `order_payments`, `order_reviews`, and `shipment_analytics`.
- Check constraints ensure non-negative prices, freight values, quantities, lead times, and valid review scores (`1..5`).
- Unique constraints prevent duplicate `users.email`, `roles.name`, and duplicate composite keys on `order_items` / `order_payments`.
