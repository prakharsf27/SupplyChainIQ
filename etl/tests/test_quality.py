from pathlib import Path

import pandas as pd

from etl.transformations.bronze import run_bronze_ingestion
from etl.transformations.gold import run_gold_transformation
from etl.transformations.silver import run_silver_transformation
from etl.validation.quality_checks import run_data_quality_checks


def test_quality_check_catches_leaked_column(synthetic_raw_dir: Path, tmp_path: Path) -> None:
    bronze_dir = tmp_path / "bronze"
    silver_dir = tmp_path / "silver"
    gold_dir = tmp_path / "gold"

    run_bronze_ingestion(synthetic_raw_dir, bronze_dir)
    run_silver_transformation(bronze_dir, silver_dir)
    run_gold_transformation(silver_dir, gold_dir)

    ml_path = gold_dir / "ml_features_delivery.parquet"
    df = pd.read_parquet(ml_path)
    df["delivered_customer_ts"] = pd.Timestamp("2018-01-25", tz="UTC")
    df.to_parquet(ml_path, index=False)

    dq = run_data_quality_checks(bronze_dir, silver_dir, gold_dir)
    assert dq["overall_status"] == "FAILED"
    failed_names = {c["check_name"] for c in dq["checks"] if not c["passed"]}
    assert "ml_features_delivery_no_post_delivery_leakage" in failed_names
