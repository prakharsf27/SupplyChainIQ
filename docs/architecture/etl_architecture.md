# SupplyChainIQ — ETL Architecture & Transformations

## Medallion Pipeline Flow

```mermaid
flowchart LR
    RAW["data/raw/<br/>9 Olist CSV files<br/>(Immutable Source)"]
    BRZ["data/bronze/<br/>Lossless String Parquet<br/>+ SHA-256 Manifest"]
    SLV["data/silver/<br/>Cleaned, Typed, Deduplicated<br/>FK-Validated Parquet"]
    QUA["data/silver/quarantine/<br/>Rejected Records<br/>+ Reason & Timestamp"]
    GLD["data/gold/<br/>Star-Schema Facts/Dims<br/>Aggregates & ML Features"]
    DQ["Automated Data Quality<br/>(8 Check Categories)<br/>data_quality_report.json"]
    PG[("PostgreSQL 16<br/>Idempotent UPSERT<br/>+ pipeline_executions")]

    RAW -->|"bronze.py<br/>(checksum skip)"| BRZ
    BRZ -->|"silver.py<br/>(validate & dedup)"| SLV
    SLV -.->|"quarantine"| QUA
    SLV -->|"gold.py<br/>(aggregate & engineer)"| GLD
    GLD --> DQ
    DQ -->|"PASS gate"| PG
```

## Transformation Rules by Layer

### Bronze (`etl/transformations/bronze.py`)
- Validates all 9 required CSV files exist before starting.
- Reads every column as `dtype=str` with `keep_default_na=False` to preserve original raw values verbatim (including leading zeros in zip prefixes).
- Handles UTF-8 BOM on `product_category_name_translation.csv` via `encoding="utf-8-sig"`.
- Appends lineage metadata columns: `_source_file`, `_source_sha256`, `_ingested_at`.
- Writes `data/bronze/bronze_manifest.json` with SHA-256 checksums, byte sizes, column lists, and row counts.
- **Idempotency:** Skips rewriting any Bronze Parquet table whose source SHA-256 and byte size match the manifest.

### Silver (`etl/transformations/silver.py`)
| Dataset | Business Key | Key Cleaning & Validation Rules |
| --- | --- | --- |
| `category_translation` | `product_category_name` | Lowercase/strip, drop nulls, deduplicate |
| `customers` | `customer_id` | Strip text, `zip_code_prefix.zfill(5)`, uppercase 2-char `state`, deduplicate |
| `sellers` | `seller_id` | Strip text, `zip_code_prefix.zfill(5)`, uppercase 2-char `state`, deduplicate |
| `products` | `product_id` | Rename `product_name_lenght` → `name_length` & `product_description_lenght` → `description_length`; map PT→EN category (`unknown` if missing); quarantine negative dimensions/weights |
| `geolocation_zip` | `zip_code_prefix` | Numeric cast lat/lng; quarantine coordinates outside Brazil bounds (`lat ∈ [-35, 6]`, `lng ∈ [-75, -28]`); aggregate to zip-prefix median centroid (tracks `collapsed_duplicate_zip_samples`) |
| `orders` | `order_id` | Parse UTC timestamps; FK check to `customers`; quarantine impossible timelines (`delivered < purchase`, `delivered_customer < delivered_carrier`, `delivered_carrier < purchase`) |
| `order_items` | `(order_id, order_item_id)` | Numeric check `price >= 0`, `freight_value >= 0`, `order_item_id >= 1`; FK checks to `orders`, `products`, `sellers` |
| `order_payments` | `(order_id, payment_sequential)` | Numeric check `payment_value >= 0`, `payment_installments >= 0`; FK check to `orders` |
| `order_reviews` | `(review_id, order_id)` | Validate `review_score ∈ {1,2,3,4,5}`; sort by `review_answer_timestamp` and keep latest; FK check to `orders` |

All rejected records are preserved in `data/silver/quarantine/<table_name>_quarantine.parquet` with `_quarantine_reason` and `_quarantined_at`.

### Gold (`etl/transformations/gold.py`)
- **Dimensions & Facts:** `dim_customers`, `dim_products`, `dim_sellers`, `dim_geolocation`, `fact_orders`, `fact_order_items`, `fact_order_payments`, `fact_order_reviews`.
- **Analytics Aggregates:**
  - `shipment_analytics`: order-level delivery duration, estimated duration, delay days, `is_delayed`, item value, freight, review score, primary seller state/category.
  - `weekly_category_demand`: Monday-aligned ISO week × English product category (`order_count`, `item_quantity`, `gross_revenue`, `total_freight`, `avg_item_price`), excluding `canceled`/`unavailable` orders.
  - `seller_performance_daily`: marketplace seller × purchase date KPIs + transparent `reliability_score` (0–100: **45%** on-time delivery rate, **30%** normalized review score, **25%** non-cancellation rate; re-normalized over available components when delivered/review metrics are null).
- **Leak-Free ML Feature Tables (Parquet):**
  - `ml_features_delivery`: strictly pre-delivery features at `purchase_ts`. Prior seller historical delivery counts and delay rates use `pd.merge_asof(..., direction="backward", allow_exact_matches=False)` keyed on prior orders' `delivered_customer_ts < current_order.purchase_ts` so in-flight future outcomes never leak.
  - `ml_features_demand`: complete weekly × category calendar grid with `lag_1w/2w/4w/8w`, shifted rolling mean/std (`4w`, `8w`), and cyclic week seasonality features.
