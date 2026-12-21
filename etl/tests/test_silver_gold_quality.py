from pathlib import Path

import pandas as pd

from etl.transformations.bronze import run_bronze_ingestion
from etl.transformations.gold import run_gold_transformation
from etl.transformations.silver import run_silver_transformation
from etl.validation.quality_checks import FORBIDDEN_DELIVERY_LEAK_COLS, run_data_quality_checks


def test_silver_cleans_deduplicates_and_quarantines(
    synthetic_raw_dir: Path, tmp_path: Path
) -> None:
    bronze_dir = tmp_path / "bronze"
    silver_dir = tmp_path / "silver"
    run_bronze_ingestion(synthetic_raw_dir, bronze_dir)
    summary = run_silver_transformation(bronze_dir, silver_dir)

    assert summary["tables"]["customers"]["silver_rows"] == 2
    assert summary["tables"]["customers"]["quarantined_rows"] == 1
    assert summary["tables"]["products"]["silver_rows"] == 1
    assert summary["tables"]["products"]["quarantined_rows"] == 1
    assert summary["tables"]["geolocation_zip"]["silver_rows"] == 2
    assert summary["tables"]["geolocation_zip"]["quarantined_rows"] == 1
    assert summary["tables"]["orders"]["silver_rows"] == 3
    assert summary["tables"]["orders"]["quarantined_rows"] == 1
    assert summary["tables"]["order_items"]["silver_rows"] == 3
    assert summary["tables"]["order_items"]["quarantined_rows"] == 2
    assert summary["tables"]["order_reviews"]["silver_rows"] == 2
    assert summary["tables"]["order_reviews"]["quarantined_rows"] == 1

    # Verify typo rename and BOM handling
    products = pd.read_parquet(silver_dir / "products.parquet")
    assert products.loc[0, "category_name_en"] == "health_beauty"
    assert "name_length" in products.columns
    assert "description_length" in products.columns


def test_gold_ml_features_have_no_future_leakage_and_dq_passes(
    synthetic_raw_dir: Path, tmp_path: Path
) -> None:
    bronze_dir = tmp_path / "bronze"
    silver_dir = tmp_path / "silver"
    gold_dir = tmp_path / "gold"

    run_bronze_ingestion(synthetic_raw_dir, bronze_dir)
    run_silver_transformation(bronze_dir, silver_dir)
    run_gold_transformation(silver_dir, gold_dir)

    ml_deliv = pd.read_parquet(gold_dir / "ml_features_delivery.parquet").set_index("order_id")
    # Forbidden post-delivery columns must never appear.
    assert set(ml_deliv.columns).isdisjoint(FORBIDDEN_DELIVERY_LEAK_COLS)

    # o1 delivered late on Jan 25 -> o2 (purchased Jan 15) MUST NOT see o1's outcome!
    assert ml_deliv.loc["o1", "seller_prior_delivered_count"] == 0
    assert ml_deliv.loc["o2", "seller_prior_delivered_count"] == 0
    # o3 purchased Feb 01 -> MUST see both o1 (late) and o2 (on-time) => 2 delivered, 1 delayed (0.5)!
    assert ml_deliv.loc["o3", "seller_prior_delivered_count"] == 2
    assert ml_deliv.loc["o3", "seller_prior_delayed_count"] == 1
    assert ml_deliv.loc["o3", "seller_prior_delay_rate"] == 0.5

    # Weekly demand grid & lagged features
    ml_demand = pd.read_parquet(gold_dir / "ml_features_demand.parquet")
    assert not ml_demand.empty
    assert pd.isna(ml_demand.loc[0, "lag_1w"])

    # Quality report passes all checks
    dq = run_data_quality_checks(bronze_dir, silver_dir, gold_dir)
    assert dq["overall_status"] == "PASSED"
    assert dq["failed_checks"] == 0
