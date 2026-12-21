# SupplyChainIQ — Data Quality Report (Actual Olist Run)

> **Status:** `PASSED` (**35 / 35 checks passed, 0 failed**)
> **Verified On:** 2026-12-21 (identical across Run 1 and Run 2)
> **Source Artifact:** `data/gold/data_quality_report.json`

## Summary by Check Category

| Category | Checks Run | Result |
| --- | --- | --- |
| Missing required fields (`customers`, `sellers`, `products`, `orders`, `order_items`, `order_payments`, `order_reviews`) | 7 | **7 / 7 PASSED** (0 nulls) |
| Duplicate primary / business keys (incl. `shipment_analytics`, `weekly_category_demand`) | 9 | **9 / 9 PASSED** (0 duplicates) |
| Invalid required timestamps (`purchase_ts`, `shipping_limit_ts`, `review_creation_ts`) | 1 | **1 / 1 PASSED** (0 nulls) |
| Invalid numeric values (`price < 0`, `freight < 0`, `payment < 0`, `review_score ∉ [1..5]`) | 1 | **1 / 1 PASSED** (0 violations) |
| Foreign key integrity (Silver) | 6 | **6 / 6 PASSED** (0 orphans) |
| Impossible delivery timelines (`delivered < purchase`, `delivered < carrier`, `carrier < purchase`) | 1 | **1 / 1 PASSED** (0 violations) |
| Record count reconciliation (`bronze == silver + quarantined + collapsed_geo`) | 9 | **9 / 9 PASSED** (exact match on all 9 datasets) |
| ML post-delivery leakage guard (`ml_features_delivery`) | 1 | **1 / 1 PASSED** (0 forbidden columns) |
| **Total** | **35** | **35 / 35 PASSED** |

## Quarantined Records & Exact Reasons

Zero records were silently dropped. Every rejected record is stored in `data/silver/quarantine/` with `_quarantine_reason` and `_quarantined_at`.

| Quarantine File | Total | Reason Breakdown |
| --- | --- | --- |
| `geolocation_zip_quarantine.parquet` | 29 | `coordinates_outside_brazil_bounds`: 29 |
| `orders_quarantine.parquet` | 189 | `delivered_carrier_before_purchase`: 166; `delivered_customer_before_carrier`: 23 |
| `order_items_quarantine.parquet` | 237 | `fk_missing_order_id`: 237 (cascaded from 189 quarantined orders) |
| `order_payments_quarantine.parquet` | 194 | `fk_missing_order_id`: 194 (cascaded from 189 quarantined orders) |
| `order_reviews_quarantine.parquet` | 188 | `fk_missing_order_id`: 188 (cascaded from 189 quarantined orders) |
| **Total Quarantined** | **837** | **100% explained & auditable** |

## Additional PostgreSQL Referential & Uniqueness Verification

- **All 8 FK orphan queries** (`orders→customers`, `order_items→orders/products/sellers`, `order_payments→orders`, `order_reviews→orders`, `shipment_analytics→orders`, `seller_performance_daily→sellers`): **0 orphans**.
- **All 10 PK uniqueness queries**: **0 duplicate PK groups**.

## Identified Data Limitations & Notes

1. `olist_order_reviews_dataset.csv` has **104,720 physical lines** on disk but **99,224 logical records** (confirmed via `csv.reader`) due to embedded newlines inside quoted customer review comments.
2. `olist_geolocation_dataset.csv` has **1,000,163 raw coordinate samples**; after quarantining 29 out-of-Brazil rows, **981,123 duplicate zip-prefix samples** were collapsed into **19,011** median centroid rows (`dim_geolocation.parquet`).
3. 8 orders marked `order_status = 'delivered'` lack a `delivered_customer_ts` (so `is_delayed` is `NULL`); 6 additional delivered rows lack items/estimated date and are excluded from `ml_features_delivery.parquet` (**96,282 rows**).
4. `product_category_name_translation.csv` contains 71 Portuguese-to-English mappings; products missing a category default to `"unknown"`, and unmapped Portuguese category names are preserved cleanly (`74` total categories in Gold demand tables).
5. **Known edge case:** `ml_features_delivery.parquet` has `seller_prior_delay_rate` non-null for **91,021 / 96,282** rows (5,261 cold-start first-time seller orders) and `haversine_distance_km` non-null for **95,803 / 96,282** rows (479 unmatched zip prefixes). Phase 3 ML pipelines must handle these nulls explicitly via train-only imputation.
6. `ml_features_demand.parquet` has **4,482 / 7,844** non-zero category-weeks, meaning several smaller categories exhibit sparse/intermittent weekly demand.
