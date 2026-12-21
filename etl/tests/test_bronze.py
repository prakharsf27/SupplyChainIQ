from pathlib import Path

import pandas as pd
import pytest

from etl.transformations.bronze import run_bronze_ingestion, verify_raw_sources


def test_verify_raw_sources_reports_missing_files(tmp_path: Path) -> None:
    missing = verify_raw_sources(tmp_path)
    assert len(missing) == 9
    with pytest.raises(FileNotFoundError, match="Missing required Olist dataset"):
        run_bronze_ingestion(raw_dir=tmp_path, bronze_dir=tmp_path / "bronze")


def test_bronze_ingestion_preserves_raw_values_and_is_idempotent(
    synthetic_raw_dir: Path, tmp_path: Path
) -> None:
    bronze_dir = tmp_path / "bronze"
    manifest_1 = run_bronze_ingestion(raw_dir=synthetic_raw_dir, bronze_dir=bronze_dir)
    assert manifest_1["dataset_count"] == 9
    assert all(d["action"] == "ingested" for d in manifest_1["datasets"])
    assert all(len(d["sha256"]) == 64 for d in manifest_1["datasets"])

    # Leading zero on zip_code_prefix must be preserved verbatim as string.
    customers_df = pd.read_parquet(bronze_dir / "customers.parquet")
    assert "01037" in set(customers_df["customer_zip_code_prefix"])
    assert {"_source_file", "_source_sha256", "_ingested_at"}.issubset(customers_df.columns)

    # Re-running with unchanged raw files skips rewrites idempotently.
    manifest_2 = run_bronze_ingestion(raw_dir=synthetic_raw_dir, bronze_dir=bronze_dir)
    assert all(d["action"] == "skipped_unchanged" for d in manifest_2["datasets"])
    assert manifest_2["total_rows"] == manifest_1["total_rows"]
