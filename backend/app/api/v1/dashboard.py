from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import require_roles
from app.db.session import get_db
from app.schemas.analytics import (
    CategoryPerformanceItem,
    DashboardSummary,
    DemandTrendPoint,
    StateDeliveryStat,
)
from app.services import analytics_service as svc

router = APIRouter(
    prefix="/dashboard",
    tags=["Executive Dashboard"],
    dependencies=[Depends(require_roles("admin", "analyst", "viewer"))],
)


@router.get("/summary", response_model=DashboardSummary)
def dashboard_summary(
    start_date: date | None = None,
    end_date: date | None = None,
    category: str | None = None,
    db: Session = Depends(get_db),
) -> DashboardSummary:
    return DashboardSummary(
        **svc.get_dashboard_summary(db, start_date=start_date, end_date=end_date, category=category)
    )


@router.get("/trends", response_model=list[DemandTrendPoint])
def demand_trends(
    start_date: date | None = None,
    end_date: date | None = None,
    category: str | None = None,
    granularity: Literal["week", "month"] = "month",
    db: Session = Depends(get_db),
) -> list[DemandTrendPoint]:
    return [
        DemandTrendPoint(**row)
        for row in svc.get_demand_trends(
            db,
            start_date=start_date,
            end_date=end_date,
            category=category,
            granularity=granularity,
        )
    ]


@router.get("/categories", response_model=list[CategoryPerformanceItem])
def category_performance(
    start_date: date | None = None,
    end_date: date | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[CategoryPerformanceItem]:
    return [
        CategoryPerformanceItem(**row)
        for row in svc.get_category_performance(
            db, start_date=start_date, end_date=end_date, limit=limit
        )
    ]


@router.get("/delivery-by-state", response_model=list[StateDeliveryStat])
def delivery_by_state(
    start_date: date | None = None,
    end_date: date | None = None,
    db: Session = Depends(get_db),
) -> list[StateDeliveryStat]:
    return [
        StateDeliveryStat(**row)
        for row in svc.get_state_delivery_stats(db, start_date=start_date, end_date=end_date)
    ]


@router.get("/seller-summary")
def seller_summary(
    top_n: int = Query(default=10, ge=1, le=50),
    min_orders: int = Query(default=20, ge=1),
    db: Session = Depends(get_db),
) -> dict:
    best = svc.list_sellers(
        db, page=1, page_size=top_n, min_orders=min_orders, sort_by="reliability_score", sort_dir="desc"
    )["items"]
    worst = svc.list_sellers(
        db, page=1, page_size=top_n, min_orders=min_orders, sort_by="reliability_score", sort_dir="asc"
    )["items"]
    return {
        "entity_type": "marketplace_seller",
        "min_orders_threshold": min_orders,
        "top_performing": best,
        "underperforming": worst,
    }
