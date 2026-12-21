from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.deps import require_roles
from app.db.session import get_db
from app.schemas.analytics import (
    PaginatedResponse,
    SellerDetail,
    SellerGeoStat,
    SellerRankingItem,
)
from app.services import analytics_service as svc

router = APIRouter(
    prefix="/sellers",
    tags=["Seller Intelligence"],
    dependencies=[Depends(require_roles("admin", "analyst", "viewer"))],
)


@router.get("/methodology")
def seller_methodology() -> dict:
    return {
        "entity_type": "marketplace_seller",
        "note": "Olist sellers are marketplace sellers, not manufacturers or verified suppliers.",
        "min_delivered_orders_for_stability": svc.SELLER_MIN_HISTORY_ORDERS,
        "reliability_score_formula": {
            "range": "0-100",
            "on_time_delivery_weight": 0.45,
            "customer_review_weight": 0.30,
            "non_cancellation_weight": 0.25,
            "missing_component_handling": "Re-normalized across available components.",
        },
    }


@router.get("/geo", response_model=list[SellerGeoStat])
def seller_geography(db: Session = Depends(get_db)) -> list[SellerGeoStat]:
    return [SellerGeoStat(**r) for r in svc.get_seller_geo_stats(db)]


@router.get("", response_model=PaginatedResponse[SellerRankingItem])
def list_sellers(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    state: str | None = Query(default=None, min_length=2, max_length=2),
    min_orders: int = Query(default=1, ge=1),
    sort_by: Literal[
        "reliability_score", "total_orders", "gross_sales", "delayed_orders", "avg_delivery_days"
    ] = "reliability_score",
    sort_dir: Literal["asc", "desc"] = "desc",
    db: Session = Depends(get_db),
) -> PaginatedResponse[SellerRankingItem]:
    data = svc.list_sellers(
        db,
        page=page,
        page_size=page_size,
        state=state,
        min_orders=min_orders,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )
    return PaginatedResponse(
        items=[SellerRankingItem(**i) for i in data["items"]],
        page=data["page"],
        page_size=data["page_size"],
        total=data["total"],
        total_pages=data["total_pages"],
    )


@router.get("/{seller_id}", response_model=SellerDetail)
def seller_detail(seller_id: str, db: Session = Depends(get_db)) -> SellerDetail:
    detail = svc.get_seller_detail(db, seller_id)
    if detail is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Seller not found")
    return SellerDetail(**detail)
