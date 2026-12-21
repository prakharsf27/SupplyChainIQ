# SupplyChainIQ — Data Dictionary

> Covers all Silver cleaned Parquet tables, Gold analytics/ML Parquet tables, and PostgreSQL serving tables.
> Note: Olist sellers represent **marketplace sellers**, not manufacturers or verified suppliers.

## Silver Layer (`data/silver/*.parquet`)

| Table | Primary Key | Description |
| --- | --- | --- |
| `category_translation` | `product_category_name` | Portuguese-to-English product category mapping (BOM stripped) |
| `customers` | `customer_id` | Order-level customer record with normalized 5-digit `zip_code_prefix`, lowercase `city`, uppercase 2-letter `state` |
| `sellers` | `seller_id` | Marketplace seller record with normalized zip prefix, city, state |
| `products` | `product_id` | Product catalog with PT/EN categories (`unknown` fallback) and corrected dimension columns (`name_length`, `description_length`, `photos_qty`, `weight_g`, `length_cm`, `height_cm`, `width_cm`) |
| `geolocation_zip` | `zip_code_prefix` | Median latitude/longitude centroid per Brazilian 5-digit zip prefix (`sample_count` records number of raw samples) |
| `orders` | `order_id` | Order lifecycle timestamps (UTC) and status with FK to `customers` |
| `order_items` | `(order_id, order_item_id)` | Line-item price, freight value, shipping limit timestamp, and FKs to `orders`, `products`, `sellers` |
| `order_payments` | `(order_id, payment_sequential)` | Payment method, installments, and non-negative payment value with FK to `orders` |
| `order_reviews` | `(review_id, order_id)` | Latest review score (`1..5`), comment title/message, creation/answer timestamps with FK to `orders` |

## Gold Analytics & PostgreSQL Serving Tables

### `shipment_analytics` (Parquet & PostgreSQL)
| Column | Type | Description |
| --- | --- | --- |
| `order_id` | `varchar(64)` PK/FK | Unique order identifier |
| `customer_id` | `varchar(64)` | Customer ID |
| `customer_state` | `char(2)` | Customer Brazilian state code |
| `primary_seller_state` | `char(2)` | Seller state for `order_item_id = 1` |
| `primary_category_en` | `varchar(120)` | English category for `order_item_id = 1` |
| `order_status` | `varchar(32)` | Order lifecycle status |
| `purchase_ts` | `timestamptz` | Order purchase timestamp (UTC) |
| `delivered_customer_ts` | `timestamptz` | Actual customer delivery timestamp (nullable) |
| `estimated_delivery_ts` | `timestamptz` | Estimated delivery promise timestamp |
| `delivery_days` | `numeric(10,2)` | Actual `(delivered - purchase)` in days |
| `estimated_days` | `numeric(10,2)` | Promised `(estimated - purchase)` in days |
| `delay_days` | `numeric(10,2)` | `(delivered - estimated)` in days (positive = late) |
| `is_delayed` | `boolean` | `true` when delivered strictly after estimated date |
| `item_count` | `int` | Count of line items in order |
| `total_order_value` | `numeric(12,2)` | Sum of item prices + freight values |
| `total_freight_value` | `numeric(12,2)` | Sum of freight values |
| `avg_review_score` | `numeric(4,2)` | Mean customer review score for order |

### `weekly_category_demand` (Parquet & PostgreSQL)
| Column | Type | Description |
| --- | --- | --- |
| `week_start_date` | `date` PK | Monday start date of ISO week (UTC) |
| `category_name_en` | `varchar(120)` PK | English product category |
| `order_count` | `int` | Distinct non-canceled/non-unavailable orders |
| `item_quantity` | `int` | Total item units sold |
| `gross_revenue` | `numeric(14,2)` | Sum of item `price` |
| `total_freight` | `numeric(14,2)` | Sum of item `freight_value` |
| `avg_item_price` | `numeric(12,2)` | Mean item unit price |

### `seller_performance_daily` (Parquet & PostgreSQL)
| Column | Type | Description |
| --- | --- | --- |
| `seller_id` | `varchar(64)` PK/FK | Marketplace seller ID |
| `metric_date` | `date` PK | UTC order purchase date |
| `seller_state` | `char(2)` | Seller state |
| `total_orders` | `int` | Distinct orders fulfilled |
| `delivered_orders` | `int` | Orders with status `delivered` |
| `delayed_orders` | `int` | Delivered orders with `is_delayed = true` |
| `cancelled_orders` | `int` | Orders with status `canceled` |
| `gross_sales` | `numeric(14,2)` | Sum of item prices for seller |
| `avg_delivery_days` | `numeric(10,2)` | Average actual delivery days |
| `avg_review_score` | `numeric(4,2)` | Average review score |
| `reliability_score` | `numeric(5,2)` | Transparent weighted score 0–100 (45% on-time, 30% review, 25% non-cancellation) |

### `pipeline_executions` (PostgreSQL Operations Table)
Tracks every ETL run with `id`, `pipeline_name`, `layer`, `status`, `triggered_by`, `records_processed`, `records_rejected`, `quality_summary` (JSONB), `error_message`, `started_at`, and `finished_at`.

## Gold ML Feature Tables (`data/gold/*.parquet`)

### `ml_features_delivery.parquet`
One row per delivered order with items. **Zero post-delivery columns** (`delivered_customer_ts`, `delivered_carrier_ts`, `delivery_days`, `delay_days`, `review_score` are strictly excluded). Features include purchase calendar signals, item/weight/volume aggregates, payment summaries, `is_same_state`, `haversine_distance_km`, `estimated_days`, and strictly prior-only seller history (`seller_prior_delivered_count`, `seller_prior_delayed_count`, `seller_prior_delay_rate`). Target label: `is_delayed` (`0`/`1`).

### `ml_features_demand.parquet`
Dense weekly × English category panel with `item_quantity` target, `lag_1w`, `lag_2w`, `lag_4w`, `lag_8w`, strictly shifted rolling `roll_mean_4w`, `roll_std_4w`, `roll_mean_8w`, and calendar/cyclic features (`year`, `month`, `quarter`, `week_of_year`, `week_sin`, `week_cos`).
