from __future__ import annotations

import logging
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import Engine, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from etl.config import DATA_GOLD_DIR, PROJECT_ROOT

# Ensure backend package is importable when running ETL scripts directly.
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.session import get_engine  # noqa: E402
from app.models import (  # noqa: E402
    Customer,
    Order,
    OrderItem,
    OrderPayment,
    OrderReview,
    PipelineExecution,
    Product,
    Role,
    Seller,
    SellerPerformanceDaily,
    ShipmentAnalytics,
    WeeklyCategoryDemand,
)

logger = logging.getLogger("supplychainiq.etl.load")

DEFAULT_ROLES = (
    ("administrator", "Full system administration, ETL execution, and model management"),
    ("operations_manager", "Operational analytics, forecasting, delivery risk, and inventory"),
    ("business_analyst", "Read-only analytics, forecasts, seller scorecards, and reports"),
)

# Ordered respecting foreign-key dependencies (parents before children).
LOAD_PLAN: tuple[tuple[str, Any, list[str]], ...] = (
    ("dim_customers", Customer, ["customer_id"]),
    ("dim_products", Product, ["product_id"]),
    ("dim_sellers", Seller, ["seller_id"]),
    ("fact_orders", Order, ["order_id"]),
    ("fact_order_items", OrderItem, ["order_id", "order_item_id"]),
    ("fact_order_payments", OrderPayment, ["order_id", "payment_sequential"]),
    ("fact_order_reviews", OrderReview, ["review_id", "order_id"]),
    ("shipment_analytics", ShipmentAnalytics, ["order_id"]),
    ("weekly_category_demand", WeeklyCategoryDemand, ["week_start_date", "category_name_en"]),
    ("seller_performance_daily", SellerPerformanceDaily, ["seller_id", "metric_date"]),
)


def _df_to_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Convert a DataFrame to plain Python dicts with NaN/NaT/pd.NA mapped to None."""
    clean = df.copy()
    for col in clean.columns:
        if pd.api.types.is_datetime64_any_dtype(clean[col]):
            clean[col] = clean[col].astype(object).where(clean[col].notna(), None)
        elif str(clean[col].dtype) in ("Int64", "Float64", "boolean"):
            clean[col] = clean[col].astype(object).where(clean[col].notna(), None)
        elif pd.api.types.is_float_dtype(clean[col]):
            clean[col] = clean[col].astype(object).where(np.isfinite(clean[col]), None)
        else:
            clean[col] = clean[col].astype(object).where(clean[col].notna(), None)
    return clean.to_dict(orient="records")


def seed_default_roles(engine: Engine) -> None:
    with engine.begin() as conn:
        for name, description in DEFAULT_ROLES:
            stmt = (
                pg_insert(Role.__table__)
                .values(name=name, description=description)
                .on_conflict_do_nothing(index_elements=["name"])
            )
            conn.execute(stmt)


def upsert_table(
    engine: Engine,
    table: Any,
    pk_cols: list[str],
    df: pd.DataFrame,
    chunk_size: int = 2000,
) -> int:
    """Idempotently upsert rows into PostgreSQL using ON CONFLICT DO UPDATE."""
    if df.empty:
        return 0
    model_cols = {c.name for c in table.columns}
    selected_cols = [c for c in df.columns if c in model_cols]
    subset = df[selected_cols]
    update_cols = [c for c in selected_cols if c not in pk_cols]

    total = len(subset)
    with engine.begin() as conn:
        for start in range(0, total, chunk_size):
            batch = _df_to_records(subset.iloc[start : start + chunk_size])
            stmt = pg_insert(table).values(batch)
            if update_cols:
                update_map = {col: stmt.excluded[col] for col in update_cols}
                stmt = stmt.on_conflict_do_update(index_elements=pk_cols, set_=update_map)
            else:
                stmt = stmt.on_conflict_do_nothing(index_elements=pk_cols)
            conn.execute(stmt)
    return total


def record_pipeline_execution(
    engine: Engine,
    *,
    pipeline_name: str,
    layer: str,
    status: str,
    records_processed: int = 0,
    records_rejected: int = 0,
    quality_summary: dict | None = None,
    error_message: str | None = None,
    started_at: datetime | None = None,
    finished_at: datetime | None = None,
) -> uuid.UUID:
    exec_id = uuid.uuid4()
    with Session(engine) as session:
        row = PipelineExecution(
            id=exec_id,
            pipeline_name=pipeline_name,
            layer=layer,
            status=status,
            records_processed=records_processed,
            records_rejected=records_rejected,
            quality_summary=quality_summary,
            error_message=error_message,
            started_at=started_at or datetime.now(UTC),
            finished_at=finished_at or datetime.now(UTC),
        )
        session.add(row)
        session.commit()
    return exec_id


def load_gold_to_postgres(
    gold_dir: Path = DATA_GOLD_DIR,
    engine: Engine | None = None,
    chunk_size: int = 2000,
) -> dict[str, Any]:
    """Load all Gold analytics and dimension Parquet tables into PostgreSQL idempotently."""
    target_engine = engine or get_engine()
    seed_default_roles(target_engine)

    loaded_counts: dict[str, int] = {}
    db_counts: dict[str, int] = {}

    for parquet_name, model_cls, pk_cols in LOAD_PLAN:
        path = gold_dir / f"{parquet_name}.parquet"
        if not path.is_file():
            raise FileNotFoundError(f"Expected Gold Parquet table missing: {path}")
        df = pd.read_parquet(path)
        table = model_cls.__table__
        rows_upserted = upsert_table(target_engine, table, pk_cols, df, chunk_size=chunk_size)
        loaded_counts[table.name] = rows_upserted
        with target_engine.connect() as conn:
            db_counts[table.name] = int(conn.execute(select(func.count()).select_from(table)).scalar_one())
        logger.info(
            "PostgreSQL upserted %s: %d rows submitted, %d total rows in DB",
            table.name,
            rows_upserted,
            db_counts[table.name],
        )

    return {
        "layer": "postgres_load",
        "loaded_counts": loaded_counts,
        "db_table_counts": db_counts,
        "total_upserted": sum(loaded_counts.values()),
        "total_db_rows": sum(db_counts.values()),
    }
