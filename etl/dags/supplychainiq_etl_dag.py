"""Apache Airflow DAG for the SupplyChainIQ Olist medallion ETL pipeline.

Execution flow:
    verify_raw_sources -> bronze_ingest -> silver_transform -> gold_transform
        -> data_quality_checks -> load_postgres
"""

from __future__ import annotations

import logging
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from airflow import DAG
from airflow.operators.python import PythonOperator

PROJECT_ROOT = Path(__file__).resolve().parents[2]
for path_entry in (PROJECT_ROOT, PROJECT_ROOT / "backend"):
    if str(path_entry) not in sys.path:
        sys.path.insert(0, str(path_entry))

logger = logging.getLogger("supplychainiq.airflow.etl")


def _task_verify_sources() -> None:
    from etl.transformations.bronze import verify_raw_sources

    missing = verify_raw_sources()
    if missing:
        raise FileNotFoundError(f"Missing required Olist CSV files: {', '.join(missing)}")
    logger.info("All 9 required Olist CSV files verified.")


def _task_bronze() -> None:
    from etl.transformations.bronze import run_bronze_ingestion

    manifest = run_bronze_ingestion()
    logger.info("Bronze finished: %d rows", manifest["total_rows"])


def _task_silver() -> None:
    from etl.transformations.silver import run_silver_transformation

    summary = run_silver_transformation()
    logger.info(
        "Silver finished: %d clean rows, %d quarantined",
        summary["total_silver_rows"],
        summary["total_quarantined_rows"],
    )


def _task_gold() -> None:
    from etl.transformations.gold import run_gold_transformation

    summary = run_gold_transformation()
    logger.info("Gold finished: %d tables", summary["table_count"])


def _task_validate() -> None:
    from etl.validation.quality_checks import run_data_quality_checks

    report = run_data_quality_checks()
    if report["overall_status"] != "PASSED":
        raise RuntimeError(f"Data quality failed: {report['failed_checks']} check(s)")
    logger.info("Data quality passed: %d/%d checks", report["passed_checks"], report["total_checks"])


def _task_load_postgres() -> None:
    from etl.scripts.load_postgres import load_gold_to_postgres, record_pipeline_execution

    from app.db.session import get_engine

    started_at = datetime.now(UTC)
    result = load_gold_to_postgres()
    record_pipeline_execution(
        get_engine(),
        pipeline_name="olist_medallion_etl",
        layer="airflow_full",
        status="succeeded",
        records_processed=result["total_upserted"],
        started_at=started_at,
        finished_at=datetime.now(UTC),
    )
    logger.info("PostgreSQL load finished: %d upserted rows", result["total_upserted"])


default_args = {
    "owner": "supplychainiq-data-eng",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=2),
    "execution_timeout": timedelta(minutes=30),
}

with DAG(
    dag_id="supplychainiq_olist_etl",
    description="Bronze -> Silver -> Gold -> DQ -> PostgreSQL ETL for Olist dataset",
    default_args=default_args,
    schedule="@daily",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    tags=["supplychainiq", "etl", "olist", "medallion"],
) as dag:
    verify_sources = PythonOperator(
        task_id="verify_raw_sources",
        python_callable=_task_verify_sources,
    )
    bronze_ingest = PythonOperator(
        task_id="bronze_ingest",
        python_callable=_task_bronze,
    )
    silver_transform = PythonOperator(
        task_id="silver_transform",
        python_callable=_task_silver,
    )
    gold_transform = PythonOperator(
        task_id="gold_transform",
        python_callable=_task_gold,
    )
    data_quality_checks = PythonOperator(
        task_id="data_quality_checks",
        python_callable=_task_validate,
    )
    load_postgres = PythonOperator(
        task_id="load_postgres",
        python_callable=_task_load_postgres,
    )

    verify_sources >> bronze_ingest >> silver_transform >> gold_transform >> data_quality_checks >> load_postgres
