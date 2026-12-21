from __future__ import annotations

import hashlib
import json
import logging
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from etl.config import DATA_BRONZE_DIR, DATA_RAW_DIR, REQUIRED_SOURCE_DATASETS, SourceDatasetSpec

logger = logging.getLogger("supplychainiq.etl.bronze")


def compute_sha256(file_path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as fh:
        while chunk := fh.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def verify_raw_sources(raw_dir: Path = DATA_RAW_DIR) -> list[str]:
    """Return a list of missing required Olist CSV filenames."""
    missing: list[str] = []
    for spec in REQUIRED_SOURCE_DATASETS:
        if not (raw_dir / spec.filename).is_file():
            missing.append(spec.filename)
    return missing


def _load_existing_manifest(manifest_path: Path) -> dict[str, dict]:
    if not manifest_path.is_file():
        return {}
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        return {entry["logical_name"]: entry for entry in payload.get("datasets", [])}
    except (json.JSONDecodeError, KeyError, TypeError):
        return {}


def _ingest_single_dataset(
    spec: SourceDatasetSpec,
    raw_dir: Path,
    bronze_dir: Path,
    previous_entry: dict | None,
    ingested_at: str,
) -> dict:
    src_path = raw_dir / spec.filename
    sha256 = compute_sha256(src_path)
    byte_size = src_path.stat().st_size
    out_path = bronze_dir / f"{spec.logical_name}.parquet"

    if (
        previous_entry
        and previous_entry.get("sha256") == sha256
        and previous_entry.get("byte_size") == byte_size
        and out_path.is_file()
    ):
        logger.info("Bronze skip (unchanged checksum): %s (%s rows)", spec.logical_name, previous_entry["row_count"])
        return {**previous_entry, "action": "skipped_unchanged"}

    # Read everything as raw strings without NA coercion to preserve original values verbatim.
    df = pd.read_csv(
        src_path,
        dtype=str,
        keep_default_na=False,
        encoding=spec.encoding,
        low_memory=False,
    )
    row_count = int(len(df))
    original_columns = list(df.columns)

    df["_source_file"] = spec.filename
    df["_source_sha256"] = sha256
    df["_ingested_at"] = ingested_at

    bronze_dir.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out_path, index=False, engine="pyarrow")
    logger.info("Bronze ingested: %s -> %s (%d rows)", spec.filename, out_path.name, row_count)

    return {
        "logical_name": spec.logical_name,
        "source_file": spec.filename,
        "output_file": str(out_path.name),
        "sha256": sha256,
        "byte_size": byte_size,
        "row_count": row_count,
        "column_count": len(original_columns),
        "columns": original_columns,
        "ingested_at": ingested_at,
        "action": "ingested",
    }


def run_bronze_ingestion(
    raw_dir: Path = DATA_RAW_DIR,
    bronze_dir: Path = DATA_BRONZE_DIR,
) -> dict:
    """Validate all 9 Olist CSVs and persist immutable string-preserving Bronze Parquet files."""
    missing = verify_raw_sources(raw_dir)
    if missing:
        raise FileNotFoundError(
            f"Missing required Olist dataset file(s) in {raw_dir}: {', '.join(missing)}"
        )

    bronze_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = bronze_dir / "bronze_manifest.json"
    previous_manifest = _load_existing_manifest(manifest_path)
    ingested_at = datetime.now(UTC).isoformat()

    entries: list[dict] = []
    for spec in REQUIRED_SOURCE_DATASETS:
        entry = _ingest_single_dataset(
            spec=spec,
            raw_dir=raw_dir,
            bronze_dir=bronze_dir,
            previous_entry=previous_manifest.get(spec.logical_name),
            ingested_at=ingested_at,
        )
        entries.append(entry)

    total_rows = sum(e["row_count"] for e in entries)
    manifest = {
        "layer": "bronze",
        "generated_at": ingested_at,
        "raw_dir": str(raw_dir),
        "dataset_count": len(entries),
        "total_rows": total_rows,
        "datasets": entries,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    logger.info("Bronze complete: %d datasets, %d total raw rows", len(entries), total_rows)
    return manifest
