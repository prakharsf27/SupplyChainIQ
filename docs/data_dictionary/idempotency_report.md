# SupplyChainIQ — ETL Idempotency Audit Report

> **Verdict:** **IDEMPOTENCY VERIFIED (`PASS`)**
> **Executions Compared:** Run 1 (`3d2fc395-f567-4959-8881-3c5b064a56ad`) vs Run 2 (`9bfe3af6-e90d-4ab5-9d35-9d99f1341310`)

## Comparison Matrix

| Dimension | Run 1 | Run 2 | Match / Behavior |
| --- | --- | --- | --- |
| Overall Pipeline Status | `succeeded` | `succeeded` | Exact match |
| Execution Duration | `173.86s` | `158.08s` | Run 2 ~16s faster (Bronze skipped) |
| Bronze Datasets Count | `9` (`1,550,922` rows) | `9` (`1,550,922` rows) | Exact match |
| Bronze Action | All `9` `ingested` | All `9` `skipped_unchanged` | **SHA-256 skip verified** |
| Bronze SHA-256 Checksums | 9/9 recorded | 9/9 identical | **Exact match** |
| Silver Retained Rows | `568,962` | `568,962` | **Exact match (every table)** |
| Silver Quarantined Rows | `837` | `837` | **Exact match (every table & reason)** |
| Gold Table Row Counts | 13 tables identical | 13 tables identical | **Exact match (every table)** |
| PostgreSQL Table Row Counts | 10 tables (`722,887` rows) + `3` roles | 10 tables (`722,887` rows) + `3` roles | **Exact match — 0 duplicate inserts** |
| Data Quality Checks | `PASSED` (`35/35`) | `PASSED` (`35/35`) | **Exact match (identical check details)** |
| PK Uniqueness (PostgreSQL) | 0 duplicate PK groups | 0 duplicate PK groups | **Verified across all 10 tables** |
| FK Integrity (PostgreSQL) | 0 orphan rows | 0 orphan rows | **Verified across all 8 FK relationships** |
| `pipeline_executions` Audit Log | 1st row inserted | 2nd row inserted (append-only audit) | **Expected audit behavior** |

## Detailed Behaviour Verification

1. **Bronze Layer:** Every dataset's SHA-256 checksum and byte size matched `bronze_manifest.json`, so Run 2 reported `skipped_unchanged` for all 9 files without rewriting raw Parquet snapshots.
2. **Silver & Quarantine Layers:** Deterministic cleaning, deduplication, and FK validation produced identical row counts and identical quarantine reason breakdowns (`29` geolocation, `189` orders, `237` order_items, `194` order_payments, `188` order_reviews).
3. **Gold Layer:** All 13 Gold Parquet tables matched Run 1 row-for-row (`dim_*`, `fact_*`, `shipment_analytics`, `weekly_category_demand`, `seller_performance_daily`, `ml_features_delivery`, `ml_features_demand`).
4. **PostgreSQL UPSERT (`ON CONFLICT DO UPDATE`):** Submitting all `722,887` rows a second time left every table's row count completely unchanged with **0 duplicate PK groups** and **0 FK orphans**.
5. **Default RBAC Roles:** `seed_default_roles` used `ON CONFLICT DO NOTHING` — `roles` stayed at exactly `3` rows.
6. **Analytical Consistency:** Repeated execution produced zero unexpected drift in counts or aggregates; `pipeline_executions` correctly appended a separate audit row for each run.

## Limitations & Recommendations

- **Run 2 still re-runs Silver, Gold, and PostgreSQL UPSERT** even when Bronze checksums are unchanged. This guarantees end-to-end idempotency verification at the cost of ~2.6 minutes runtime; an optional `--skip-unchanged` hash-gate across Silver/Gold can be added later if faster incremental runs are needed.
- **No timestamp/row-level hash diff** is computed inside PostgreSQL `ON CONFLICT DO UPDATE` beyond PK/row counts and DQ checks; adding `updated_at` / content checksums could speed up future delta loads.
- **Airflow runtime** was validated structurally (syntax, DAG ID, retries, task dependencies) without spinning up an Airflow scheduler container (Docker is not installed in this local environment).
