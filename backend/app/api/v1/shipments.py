from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.deps import require_roles
from app.db.session import get_db
from app.schemas.analytics import (
    DeliveryStatusStat,
    DeliveryTimeBucket,
    PaginatedResponse,
    ShipmentDetail,
    ShipmentItem,
    StateDeliveryStat,
)
from app.services import analytics_service as svc

router = APIRouter(
    prefix="/shipments",
    tags=["Shipment Analytics"],
    dependencies=[Depends(require_roles("admin", "analyst", "viewer"))],
)


@router.get("", response_model=PaginatedResponse[ShipmentItem])
def list_shipments(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    start_date: date | None = None,
    end_date: date | None = None,
    category: str | None = None,
    state: str | None = Query(default=None, min_length=2, max_length=2),
    order_status: str | None = None,
    delayed_only: bool | None = None,
    search: str | None = None,
    sort_by: Literal["purchase_ts", "delivery_days", "delay_days", "total_order_value"] = "purchase_ts",
    sort_dir: Literal["asc", "desc"] = "desc",
    db: Session = Depends(get_db),
) -> PaginatedResponse[ShipmentItem]:
    data = svc.list_shipments(
        db,
        page=page,
        page_size=page_size,
        start_date=start_date,
        end_date=end_date,
        category=category,
        state=state,
        status=order_status,
        delayed_only=delayed_only,
        search=search,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )
    return PaginatedResponse(
        items=[ShipmentItem(**i) for i in data["items"]],
        page=data["page"],
        page_size=data["page_size"],
        total=data["total"],
        total_pages=data["total_pages"],
    )


@router.get("/stats/status", response_model=list[DeliveryStatusStat])
def shipment_status_stats(db: Session = Depends(get_db)) -> list[DeliveryStatusStat]:
    return [DeliveryStatusStat(**r) for r in svc.get_delivery_status_stats(db)]


@router.get("/stats/by-state", response_model=list[StateDeliveryStat])
def shipment_state_stats(
    start_date: date | None = None,
    end_date: date | None = None,
    db: Session = Depends(get_db),
) -> list[StateDeliveryStat]:
    return [
        StateDeliveryStat(**r)
        for r in svc.get_state_delivery_stats(db, start_date=start_date, end_date=end_date)
    ]


@router.get("/stats/delivery-time", response_model=list[DeliveryTimeBucket])
def delivery_time_buckets(db: Session = Depends(get_db)) -> list[DeliveryTimeBucket]:
    return [DeliveryTimeBucket(**r) for r in svc.get_delivery_time_buckets(db)]


@router.get("/{order_id}", response_model=ShipmentDetail)
def shipment_detail(order_id: str, db: Session = Depends(get_db)) -> ShipmentDetail:
    detail = svc.get_shipment_detail(db, order_id)
    if detail is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shipment not found")
    return ShipmentDetail(**detail)
