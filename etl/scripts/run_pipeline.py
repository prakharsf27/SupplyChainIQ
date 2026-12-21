from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import UTC, datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(PROJECT_ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.db.session import get_engine  # noqa: E402
from etl.config import DATA_BRONZE_DIR, DATA_GOLD_DIR, DATA_RAW_DIR, DATA_SILVER_DIR  # noqa: E402
from etl.scripts.load_postgres import load_gold_to_postgres, record_pipeline_execution  # noqa: E402
from etl.transformations.bronze import run_bronze_ingestion  # noqa: E402
from etl.transformations.gold import run_gold_transformation  # noqa: E402
from etl.transformations.silver import run_silver_transformation  # noqa: E402
from etl.validation.quality_checks import run_data_quality_checks  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("supplychainiq.etl.cli")


def run_pipeline(
    layer: str = "all",
    raw_dir: Path = DATA_RAW_DIR,
    bronze_dir: Path = DATA_BRONZE_DIR,
    silver_dir: Path = DATA_SILVER_DIR,
    gold_dir: Path = DATA_GOLD_DIR,
    track_in_db: bool = True,
) -> dict:
    started_at = datetime.now(UTC)
    summary: dict = {"requested_layer": layer, "started_at": started_at.isoformat()}
    records_processed = 0
    records_rejected = 0
    quality_summary: dict | None = None

    try:
        if layer in ("all", "bronze"):
            bronze_res = run_bronze_ingestion(raw_dir=raw_dir, bronze_dir=bronze_dir)
            summary["bronze"] = bronze_res
            records_processed = bronze_res["total_rows"]

        if layer in ("all", "silver"):
            silver_res = run_silver_transformation(bronze_dir=bronze_dir, silver_dir=silver_dir)
            summary["silver"] = silver_res
            records_processed = silver_res["total_silver_rows"]
            records_rejected = silver_res["total_quarantined_rows"]

        if layer in ("all", "gold"):
            gold_res = run_gold_transformation(silver_dir=silver_dir, gold_dir=gold_dir)
            summary["gold"] = gold_res

        if layer in ("all", "validate"):
            dq_res = run_data_quality_checks(
                bronze_dir=bronze_dir, silver_dir=silver_dir, gold_dir=gold_dir
            )
            summary["data_quality"] = dq_res
            quality_summary = {
                "overall_status": dq_res["overall_status"],
                "total_checks": dq_res["total_checks"],
                "passed_checks": dq_res["passed_checks"],
                "failed_checks": dq_res["failed_checks"],
            }
            if dq_res["overall_status"] != "PASSED":
                raise RuntimeError(
                    f"Data quality validation failed: {dq_res['failed_checks']} check(s) failed"
                )

        if layer in ("all", "load"):
            load_res = load_gold_to_postgres(gold_dir=gold_dir)
            summary["postgres_load"] = load_res
            records_processed = load_res["total_upserted"]

        finished_at = datetime.now(UTC)
        summary["finished_at"] = finished_at.isoformat()
        summary["status"] = "succeeded"

        if track_in_db:
            exec_id = record_pipeline_execution(
                get_engine(),
                pipeline_name="olist_medallion_etl",
                layer=layer,
                status="succeeded",
                records_processed=records_processed,
                records_rejected=records_rejected,
                quality_summary=quality_summary,
                started_at=started_at,
                finished_at=finished_at,
            )
            summary["pipeline_execution_id"] = str(exec_id)
        return summary

    except Exception as exc:
        finished_at = datetime.now(UTC)
        logger.exception("ETL pipeline failed at layer=%s", layer)
        if track_in_db:
            try:
                record_pipeline_execution(
                    get_engine(),
                    pipeline_name="olist_medallion_etl",
                    layer=layer,
                    status="failed",
                    records_processed=records_processed,
                    records_rejected=records_rejected,
                    quality_summary=quality_summary,
                    error_message=str(exc),
                    started_at=started_at,
                    finished_at=finished_at,
                )
            except Exception:
                logger.warning("Could not persist failed pipeline execution to PostgreSQL")
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description="SupplyChainIQ Olist ETL Pipeline Runner")
    parser.add_argument(
        "--layer",
        choices=["all", "bronze", "silver", "gold", "validate", "load"],
        default="all",
        help="Pipeline stage to execute (default: all)",
    )
    parser.add_argument("--no-db-track", action="store_true", help="Skip pipeline_executions logging")
    parser.add_argument("--json", action="store_true", help="Print JSON summary to stdout")
    args = parser.parse_args()

    result = run_pipeline(layer=args.layer, track_in_db=not args.no_db_track)
    if args.json:
        print(json.dumps(result, indent=2, default=str))
    else:
        print(f"ETL completed cleanly (layer={args.layer}, status={result['status']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
