from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import require_roles
from app.db.session import get_db
from app.models import ModelMetric, ModelRegistry
from app.schemas.ops import ModelMetricItem, ModelRegistryItem

router = APIRouter(
    prefix="/models",
    tags=["ML Model Registry & Metrics"],
    dependencies=[Depends(require_roles("admin"))],
)


@router.get("", response_model=list[ModelRegistryItem])
def list_models(db: Session = Depends(get_db)) -> list[ModelRegistryItem]:
    rows = (
        db.execute(select(ModelRegistry).order_by(ModelRegistry.trained_at.desc()))
        .scalars()
        .all()
    )
    return [
        ModelRegistryItem(
            id=r.id,
            model_name=r.model_name,
            task_type=r.task_type,
            algorithm=r.algorithm,
            version=r.version,
            is_active=r.is_active,
            metadata_json=r.metadata_json,
            trained_at=r.trained_at,
        )
        for r in rows
    ]


@router.get("/{model_id}/metrics", response_model=list[ModelMetricItem])
def get_model_metrics(model_id: uuid.UUID, db: Session = Depends(get_db)) -> list[ModelMetricItem]:
    exists = db.execute(select(ModelRegistry.id).where(ModelRegistry.id == model_id)).first()
    if exists is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")
    rows = (
        db.execute(
            select(ModelMetric)
            .where(ModelMetric.model_id == model_id)
            .order_by(ModelMetric.split_name, ModelMetric.metric_name)
        )
        .scalars()
        .all()
    )
    return [
        ModelMetricItem(
            split_name=r.split_name,
            metric_name=r.metric_name,
            metric_value=float(r.metric_value),
            metadata_json=r.metadata_json,
        )
        for r in rows
    ]
