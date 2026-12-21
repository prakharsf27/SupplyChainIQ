from __future__ import annotations

from decimal import Decimal

import pandas as pd
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import AuthenticatedUser, require_roles
from app.db.session import get_db
from app.models import ModelRegistry, PredictionLog
from app.schemas.ml import (
    BatchDeliveryPredictionRequest,
    BatchDeliveryPredictionResponse,
    DeliveryPredictionInput,
    DeliveryPredictionResponse,
    ShapFactor,
)
from app.services.ml_service import get_delivery_predictor

router = APIRouter(prefix="/predictions/delivery", tags=["Delivery Delay Prediction"])


def _score_single(
    item: DeliveryPredictionInput,
    user: AuthenticatedUser,
    db: Session,
) -> DeliveryPredictionResponse:
    predictor = get_delivery_predictor()
    row_dict = item.model_dump(exclude={"include_shap"})
    row_dict["customer_state"] = row_dict["customer_state"].upper()
    row_dict["primary_seller_state"] = row_dict["primary_seller_state"].upper()
    row_dict["primary_category_en"] = row_dict["primary_category_en"].lower()
    row_dict["primary_payment_type"] = row_dict["primary_payment_type"].lower()

    df_row = pd.DataFrame([row_dict])
    if item.include_shap:
        exp = predictor.explain_one(df_row, top_k=8)
        prob = float(exp["delay_probability"])
        risk_level = exp["risk_level"]
        shap_factors = [ShapFactor(**f) for f in exp["top_factors"]]
        shap_raw = exp["top_factors"]
    else:
        pred = predictor.predict(df_row).iloc[0]
        prob = float(pred["delay_probability"])
        risk_level = str(pred["risk_level"])
        shap_factors = None
        shap_raw = None

    model_row = db.execute(
        select(ModelRegistry).where(
            ModelRegistry.model_name == "supplychainiq_delivery_delay_classifier",
            ModelRegistry.is_active.is_(True),
        )
    ).scalar_one_or_none()
    model_version = model_row.version if model_row else "1"

    log_entry = PredictionLog(
        order_id=item.order_id,
        requested_by=user.id,
        model_id=model_row.id if model_row else None,
        model_version=model_version,
        delay_probability=Decimal(str(round(prob, 4))),
        risk_level=risk_level,
        input_snapshot=row_dict,
        shap_top_factors=shap_raw,
    )
    db.add(log_entry)
    db.commit()
    db.refresh(log_entry)

    return DeliveryPredictionResponse(
        prediction_id=log_entry.id,
        order_id=item.order_id,
        delay_probability=prob,
        risk_level=risk_level,  # type: ignore[arg-type]
        is_flagged_delayed=prob >= predictor.medium_cutoff,
        threshold_used=predictor.medium_cutoff,
        model_name="supplychainiq_delivery_delay_classifier",
        model_version=model_version,
        shap_top_factors=shap_factors,
    )


@router.post("", response_model=DeliveryPredictionResponse)
def predict_delivery_delay(
    payload: DeliveryPredictionInput,
    user: AuthenticatedUser = Depends(require_roles("admin", "analyst")),
    db: Session = Depends(get_db),
) -> DeliveryPredictionResponse:
    return _score_single(payload, user, db)


@router.post("/batch", response_model=BatchDeliveryPredictionResponse)
def predict_delivery_delay_batch(
    payload: BatchDeliveryPredictionRequest,
    user: AuthenticatedUser = Depends(require_roles("admin", "analyst")),
    db: Session = Depends(get_db),
) -> BatchDeliveryPredictionResponse:
    results = [_score_single(item, user, db) for item in payload.orders]
    version = results[0].model_version if results else "1"
    return BatchDeliveryPredictionResponse(
        count=len(results),
        model_name="supplychainiq_delivery_delay_classifier",
        model_version=version,
        predictions=results,
    )


@router.get(
    "/history",
    dependencies=[Depends(require_roles("admin", "analyst", "viewer"))],
)
def list_prediction_history(
    limit: int = Query(default=25, ge=1, le=200),
    risk_level: str | None = None,
    db: Session = Depends(get_db),
) -> list[dict]:
    stmt = select(PredictionLog).order_by(PredictionLog.created_at.desc()).limit(limit)
    if risk_level:
        stmt = stmt.where(PredictionLog.risk_level == risk_level.title())
    rows = db.execute(stmt).scalars().all()
    return [
        {
            "id": str(r.id),
            "order_id": r.order_id,
            "delay_probability": float(r.delay_probability),
            "risk_level": r.risk_level,
            "model_version": r.model_version,
            "shap_top_factors": r.shap_top_factors,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
