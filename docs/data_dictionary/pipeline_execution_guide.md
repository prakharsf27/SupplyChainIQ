# SupplyChainIQ — ETL Pipeline Execution Guide

## Prerequisites
1. All 9 Olist CSV files placed in `data/raw/`.
2. Local PostgreSQL 16 running with database `supplychainiq` and `.env` configured.
3. Alembic migrations applied:
   ```bash
   cd backend && .venv/bin/alembic upgrade head
   ```

## Option 1: Standalone CLI Runner (Recommended for Local Dev)

```bash
# Run full pipeline: Bronze -> Silver -> Gold -> DQ Validation -> PostgreSQL Load
backend/.venv/bin/python etl/scripts/run_pipeline.py --layer all

# Or run individual stages
backend/.venv/bin/python etl/scripts/run_pipeline.py --layer bronze
backend/.venv/bin/python etl/scripts/run_pipeline.py --layer silver
backend/.venv/bin/python etl/scripts/run_pipeline.py --layer gold
backend/.venv/bin/python etl/scripts/run_pipeline.py --layer validate
backend/.venv/bin/python etl/scripts/run_pipeline.py --layer load

# Print JSON summary output
backend/.venv/bin/python etl/scripts/run_pipeline.py --layer all --json
```

## Option 2: Apache Airflow Orchestration

DAG file: [`etl/dags/supplychainiq_etl_dag.py`](../../etl/dags/supplychainiq_etl_dag.py)
- **DAG ID:** `supplychainiq_olist_etl`
- **Schedule:** `@daily` (`catchup=False`, `max_active_runs=1`)
- **Retries:** `2` retries with `2 min` retry delay
- **Task Graph:** `verify_raw_sources >> bronze_ingest >> silver_transform >> gold_transform >> data_quality_checks >> load_postgres`

Install Airflow in a **separate** environment (to avoid dependency conflicts with FastAPI/Pydantic) using `etl/requirements-airflow.txt`, point `AIRFLOW__CORE__DAGS_FOLDER` to `etl/dags/`, and trigger:
```bash
airflow dags trigger supplychainiq_olist_etl
```

## Running ETL Tests

```bash
PYTHONPATH=".:backend" backend/.venv/bin/pytest etl/tests -v
```
