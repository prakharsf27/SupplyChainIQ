# SupplyChainIQ — ETL Execution Report (Phase 2)

> **Pipeline:** `olist_medallion_etl` (`etl/scripts/run_pipeline.py --layer all`)
> **Status:** **Succeeded** (Exit Code `0`, DQ **35/35 PASSED**)
> **Environment:** Local macOS, Python 3.11.18 (`uv`), PostgreSQL 16.16 (Homebrew), Alembic `b31542b6bf4e`

## 1. Execution Summary

| Run | Execution ID | Status | Duration | Processed | Rejected | DQ Status |
| --- | --- | --- | --- | --- | --- | --- |
| **Run 1** | `3d2fc395-f567-4959-8881-3c5b064a56ad` | `succeeded` | `173.86s` (2m54s) | `722,887` | `837` | `PASSED` (35/35) |
| **Run 2** | `9bfe3af6-e90d-4ab5-9d35-9d99f1341310` | `succeeded` | `158.08s` (2m38s) | `722,887` | `837` | `PASSED` (35/35) |

## 2. Raw → Bronze → Silver Reconciliation

| Source CSV | Raw / Bronze Rows | Bronze SHA-256 (prefix) | Silver Rows | Quarantined | Collapsed Geo |
| --- | --- | --- | --- | --- | --- |
| `olist_customers_dataset.csv` | 99,441 | `983a422239e1` | 99,441 | 0 | — |
| `olist_geolocation_dataset.csv` | 1,000,163 | `b514f6fc991b` | 19,011 | 29 | 981,123 |
| `olist_order_items_dataset.csv` | 112,650 | `0bc4d068c4fe` | 112,413 | 237 | — |
| `olist_order_payments_dataset.csv` | 103,886 | `4f713964f281` | 103,692 | 194 | — |
| `olist_order_reviews_dataset.csv` | 99,224* | `012b61c7593e` | 99,036 | 188 | — |
| `olist_orders_dataset.csv` | 99,441 | `8df58ef3d2d7` | 99,252 | 189 | — |
| `olist_products_dataset.csv` | 32,951 | `3e6569628a17` | 32,951 | 0 | — |
| `olist_sellers_dataset.csv` | 3,095 | `1f643d2b9503` | 3,095 | 0 | — |
| `product_category_name_translation.csv` | 71 | `a81f0d1f27b2` | 71 | 0 | — |
| **Total** | **1,550,922** | — | **568,962** | **837** | **981,123** |

*\*`olist_order_reviews_dataset.csv` contains 104,720 physical lines due to embedded newlines inside quoted review comments; RFC-4180 parsing (`csv.reader` and `pandas.read_csv`) yields 99,224 logical records.*

## 3. Gold Parquet Tables (`data/gold/`)

| Table | Row Count | Loaded to PostgreSQL |
| --- | --- | --- |
| `dim_customers.parquet` | 99,441 | Yes (`customers`) |
| `dim_products.parquet` | 32,951 | Yes (`products`) |
| `dim_sellers.parquet` | 3,095 | Yes (`sellers`) |
| `dim_geolocation.parquet` | 19,011 | No (centroid lookup in Parquet) |
| `fact_orders.parquet` | 99,252 | Yes (`orders`) |
| `fact_order_items.parquet` | 112,413 | Yes (`order_items`) |
| `fact_order_payments.parquet` | 103,692 | Yes (`order_payments`) |
| `fact_order_reviews.parquet` | 99,036 | Yes (`order_reviews`) |
| `shipment_analytics.parquet` | 99,252 | Yes (`shipment_analytics`) |
| `weekly_category_demand.parquet` | 4,482 | Yes (`weekly_category_demand`) |
| `seller_performance_daily.parquet` | 69,273 | Yes (`seller_performance_daily`) |
| `ml_features_delivery.parquet` | 96,282 | Parquet only (Phase 3 ML) |
| `ml_features_demand.parquet` | 7,844 | Parquet only (Phase 3 ML) |

## 4. Analytical Snapshot (PostgreSQL)

- **Orders (`shipment_analytics`):** `99,252` total · `96,290` delivered · `7,824` delayed · `88,464` on-time · `12.57` avg delivery days · `15,815,886.51` total order value (BRL).
- **Demand (`weekly_category_demand`):** `2016-08-29` → `2018-09-03` · `74` categories · `111,864` total items · `13,471,534.78` gross revenue (BRL).

## 5. Phase 3 ML Dataset Readiness (No Training Performed)

- **`ml_features_delivery.parquet`:** shape `(96282, 30)`, range `2016-09-15` → `2018-08-29`, target `is_delayed`: **7,823 delayed (8.13%)** vs **88,459 on-time (91.87%)**. Strictly zero post-delivery leakage columns.
- **`ml_features_demand.parquet`:** shape `(7844, 18)`, `74` categories × `106` weeks (`2016-08-29` → `2018-09-03`), `4,482` non-zero category-weeks, `111,864` total item units.

## 6. Warnings & Notes

- **Zero pipeline errors or warnings** in Run 1 or Run 2 logs.
- Apache Airflow DAG ([`supplychainiq_etl_dag.py`](../../etl/dags/supplychainiq_etl_dag.py)) is implemented and validated via AST/structure tests; Airflow itself is intentionally isolated in `etl/requirements-airflow.txt` and not installed into the FastAPI venv.
- PostgreSQL UPSERT runs in ~2.5 minutes locally for 722,887 rows across 10 tables; bulk `COPY` staging could optimize this further if dataset volume grows substantially.
