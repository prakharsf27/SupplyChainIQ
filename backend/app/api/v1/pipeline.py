from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import require_roles
from app.db.session import get_db
from app.models import (
    Customer,
    Order,
    OrderItem,
    OrderPayment,
    OrderReview,
    PipelineExecution,
    Product,
    Seller,
    SellerPerformanceDaily,
    ShipmentAnalytics,
    WeeklyCategoryDemand,
)
from app.schemas.ops import PipelineRunItem

router = APIRouter(
    prefix="/pipeline",
    tags=["Pipeline Monitoring (Admin)"],
    dependencies=[Depends(require_roles("admin"))],
)


def _to_item(r: PipelineExecution) -> PipelineRunItem:
    dur = (
        round((r.finished_at - r.started_at).total_seconds(), 2)
        if r.finished_at and r.started_at
        else None
    )
    return PipelineRunItem(
        id=r.id,
        pipeline_name=r.pipeline_name,
        layer=r.layer,
        status=r.status,
        records_processed=r.records_processed,
        records_rejected=r.records_rejected,
        quality_summary=r.quality_summary,
        error_message=r.error_message,
        started_at=r.started_at,
        finished_at=r.finished_at,
        duration_seconds=dur,
    )


@router.get("/latest", response_model=PipelineRunItem | None)
def get_latest_pipeline_run(db: Session = Depends(get_db)) -> PipelineRunItem | None:
    row = db.execute(
        select(PipelineExecution).order_by(PipelineExecution.started_at.desc()).limit(1)
    ).scalar_one_or_none()
    return _to_item(row) if row else None


@router.get("/runs", response_model=list[PipelineRunItem])
def list_pipeline_runs(
    limit: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[PipelineRunItem]:
    rows = (
        db.execute(
            select(PipelineExecution).order_by(PipelineExecution.started_at.desc()).limit(limit)
        )
        .scalars()
        .all()
    )
    return [_to_item(r) for r in rows]


@router.get("/table-counts")
def get_etl_table_counts(db: Session = Depends(get_db)) -> dict[str, int]:
    models = [
        Customer,
        Product,
        Seller,
        Order,
        OrderItem,
        OrderPayment,
        OrderReview,
        ShipmentAnalytics,
        WeeklyCategoryDemand,
        SellerPerformanceDaily,
    ]
    return {
        m.__tablename__: int(db.execute(select(func.count()).select_from(m)).scalar_one() or 0)
        for m in models
    }


@router.get("/quality-report")
def get_data_quality_report() -> dict:
    # Return logical DQ content without exposing absolute server filesystem paths.
    dq_path = get_settings().data_gold_path / "data_quality_report.json"
    if not dq_path.is_file():
        return {"overall_status": "UNAVAILABLE", "checks": []}
    return json.loads(dq_path.read_text(encoding="utf-8"))
