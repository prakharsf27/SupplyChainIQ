"""Analytical query services backed directly by verified PostgreSQL ETL tables."""

from __future__ import annotations

import math
import threading
import time as _time
from datetime import UTC, date, datetime, time
from typing import Any

from sqlalchemy import String, case, cast, func, or_, select
from sqlalchemy.orm import Session

from app.models import (
    OrderItem,
    OrderPayment,
    Seller,
    SellerPerformanceDaily,
    ShipmentAnalytics,
    WeeklyCategoryDemand,
)

# Minimum delivered orders required before seller metrics are statistically stable.
SELLER_MIN_HISTORY_ORDERS = 10

# Bounded in-process TTL cache strictly for immutable historical Olist read aggregations.
# Mutable operational tables (users, copilot, scenarios, predictions, reports) are never cached.
_CACHE_TTL_SECONDS = 300.0
_CACHE_MAX_ENTRIES = 64
_cache_lock = threading.Lock()
_analytics_cache: dict[tuple[Any, ...], tuple[float, Any]] = {}


def _cache_get(key: tuple[Any, ...]) -> Any | None:
    now = _time.monotonic()
    with _cache_lock:
        entry = _analytics_cache.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if now >= expires_at:
            _analytics_cache.pop(key, None)
            return None
        return value


def _cache_set(key: tuple[Any, ...], value: Any) -> Any:
    expires_at = _time.monotonic() + _CACHE_TTL_SECONDS
    with _cache_lock:
        if len(_analytics_cache) >= _CACHE_MAX_ENTRIES:
            oldest_key = min(_analytics_cache, key=lambda k: _analytics_cache[k][0])
            _analytics_cache.pop(oldest_key, None)
        _analytics_cache[key] = (expires_at, value)
    return value


def clear_analytics_cache() -> None:
    """Explicit cache invalidation hook (e.g., after an ETL refresh or in tests)."""
    with _cache_lock:
        _analytics_cache.clear()


def _date_bounds(
    start_date: date | None, end_date: date | None
) -> tuple[datetime | None, datetime | None]:
    start_dt = (
        datetime.combine(start_date, time.min, tzinfo=UTC) if start_date else None
    )
    end_dt = (
        datetime.combine(end_date, time.max, tzinfo=UTC) if end_date else None
    )
    return start_dt, end_dt


def _apply_shipment_filters(
    stmt: Any,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    category: str | None = None,
    state: str | None = None,
    status: str | None = None,
    delayed_only: bool | None = None,
    search: str | None = None,
) -> Any:
    start_dt, end_dt = _date_bounds(start_date, end_date)
    if start_dt:
        stmt = stmt.where(ShipmentAnalytics.purchase_ts >= start_dt)
    if end_dt:
        stmt = stmt.where(ShipmentAnalytics.purchase_ts <= end_dt)
    if category:
        stmt = stmt.where(ShipmentAnalytics.primary_category_en == category.lower().strip())
    if state:
        stmt = stmt.where(ShipmentAnalytics.customer_state == state.upper().strip())
    if status:
        stmt = stmt.where(ShipmentAnalytics.order_status == status.lower().strip())
    if delayed_only is True:
        stmt = stmt.where(ShipmentAnalytics.is_delayed.is_(True))
    elif delayed_only is False:
        stmt = stmt.where(ShipmentAnalytics.is_delayed.is_(False))
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                ShipmentAnalytics.order_id.ilike(pattern),
                ShipmentAnalytics.customer_id.ilike(pattern),
                ShipmentAnalytics.primary_category_en.ilike(pattern),
            )
        )
    return stmt


def get_dashboard_summary(
    db: Session,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    category: str | None = None,
) -> dict[str, Any]:
    cache_key = ("dashboard_summary", str(start_date), str(end_date), (category or "").lower())
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    stmt = select(
        func.count(ShipmentAnalytics.order_id).label("total_orders"),
        func.count(case((ShipmentAnalytics.order_status == "delivered", 1))).label(
            "delivered_orders"
        ),
        func.count(case((ShipmentAnalytics.is_delayed.is_(True), 1))).label("delayed_orders"),
        func.count(case((ShipmentAnalytics.is_delayed.is_(False), 1))).label("on_time_orders"),
        func.count(case((ShipmentAnalytics.order_status == "canceled", 1))).label(
            "cancelled_orders"
        ),
        func.avg(ShipmentAnalytics.delivery_days).label("avg_delivery_days"),
        func.coalesce(func.sum(ShipmentAnalytics.total_order_value), 0).label("total_revenue"),
        func.count(func.distinct(ShipmentAnalytics.primary_category_en)).label("active_categories"),
        func.min(ShipmentAnalytics.purchase_ts).label("min_ts"),
        func.max(ShipmentAnalytics.purchase_ts).label("max_ts"),
    )
    stmt = _apply_shipment_filters(
        stmt, start_date=start_date, end_date=end_date, category=category
    )
    row = db.execute(stmt).mappings().one()

    seller_stmt = select(func.count(func.distinct(SellerPerformanceDaily.seller_id)))
    if start_date:
        seller_stmt = seller_stmt.where(SellerPerformanceDaily.metric_date >= start_date)
    if end_date:
        seller_stmt = seller_stmt.where(SellerPerformanceDaily.metric_date <= end_date)
    active_sellers = int(db.execute(seller_stmt).scalar_one() or 0)

    total_orders = int(row["total_orders"] or 0)
    delayed = int(row["delayed_orders"] or 0)
    on_time = int(row["on_time_orders"] or 0)
    evaluated = delayed + on_time
    total_rev = round(float(row["total_revenue"] or 0.0), 2)

    return _cache_set(
        cache_key,
        {
            "total_orders": total_orders,
            "delivered_orders": int(row["delivered_orders"] or 0),
            "delayed_orders": delayed,
            "on_time_orders": on_time,
            "cancelled_orders": int(row["cancelled_orders"] or 0),
            "on_time_delivery_pct": (
                round((on_time / evaluated) * 100.0, 2) if evaluated > 0 else 0.0
            ),
            "delayed_delivery_pct": (
                round((delayed / evaluated) * 100.0, 2) if evaluated > 0 else 0.0
            ),
            "avg_delivery_days": round(float(row["avg_delivery_days"]), 2)
            if row["avg_delivery_days"] is not None
            else None,
            "total_revenue": total_rev,
            "avg_order_value": round(total_rev / total_orders, 2) if total_orders > 0 else 0.0,
            "active_sellers": active_sellers,
            "active_categories": int(row["active_categories"] or 0),
            "date_range": {
                "min_purchase_ts": row["min_ts"].isoformat() if row["min_ts"] else None,
                "max_purchase_ts": row["max_ts"].isoformat() if row["max_ts"] else None,
            },
        },
    )


def get_demand_trends(
    db: Session,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    category: str | None = None,
    granularity: str = "month",
) -> list[dict[str, Any]]:
    if granularity == "week":
        period_expr = cast(WeeklyCategoryDemand.week_start_date, String)
    else:
        period_expr = func.to_char(WeeklyCategoryDemand.week_start_date, "YYYY-MM")

    stmt = (
        select(
            period_expr.label("period"),
            func.sum(WeeklyCategoryDemand.order_count).label("order_count"),
            func.sum(WeeklyCategoryDemand.item_quantity).label("item_quantity"),
            func.sum(WeeklyCategoryDemand.gross_revenue).label("gross_revenue"),
        )
        .group_by(period_expr)
        .order_by(period_expr)
    )
    if start_date:
        stmt = stmt.where(WeeklyCategoryDemand.week_start_date >= start_date)
    if end_date:
        stmt = stmt.where(WeeklyCategoryDemand.week_start_date <= end_date)
    if category:
        stmt = stmt.where(WeeklyCategoryDemand.category_name_en == category.lower().strip())

    return [
        {
            "period": str(r["period"]),
            "order_count": int(r["order_count"] or 0),
            "item_quantity": int(r["item_quantity"] or 0),
            "gross_revenue": round(float(r["gross_revenue"] or 0.0), 2),
        }
        for r in db.execute(stmt).mappings().all()
    ]


def get_category_performance(
    db: Session,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    stmt = (
        select(
            ShipmentAnalytics.primary_category_en.label("category_name_en"),
            func.count(ShipmentAnalytics.order_id).label("order_count"),
            func.coalesce(func.sum(ShipmentAnalytics.item_count), 0).label("item_quantity"),
            func.coalesce(func.sum(ShipmentAnalytics.total_order_value), 0).label("gross_revenue"),
            func.count(case((ShipmentAnalytics.is_delayed.is_(True), 1))).label("delayed_orders"),
            func.count(case((ShipmentAnalytics.is_delayed.is_not(None), 1))).label("eval_orders"),
        )
        .group_by(ShipmentAnalytics.primary_category_en)
        .order_by(func.sum(ShipmentAnalytics.total_order_value).desc())
        .limit(limit)
    )
    stmt = _apply_shipment_filters(stmt, start_date=start_date, end_date=end_date)

    rows = []
    for r in db.execute(stmt).mappings().all():
        ev = int(r["eval_orders"] or 0)
        delayed = int(r["delayed_orders"] or 0)
        rows.append(
            {
                "category_name_en": r["category_name_en"],
                "order_count": int(r["order_count"] or 0),
                "item_quantity": int(r["item_quantity"] or 0),
                "gross_revenue": round(float(r["gross_revenue"] or 0.0), 2),
                "delayed_orders": delayed,
                "delay_rate_pct": round((delayed / ev) * 100.0, 2) if ev > 0 else 0.0,
            }
        )
    return rows


def list_shipments(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 25,
    start_date: date | None = None,
    end_date: date | None = None,
    category: str | None = None,
    state: str | None = None,
    status: str | None = None,
    delayed_only: bool | None = None,
    search: str | None = None,
    sort_by: str = "purchase_ts",
    sort_dir: str = "desc",
) -> dict[str, Any]:
    sort_map = {
        "purchase_ts": ShipmentAnalytics.purchase_ts,
        "delivery_days": ShipmentAnalytics.delivery_days,
        "delay_days": ShipmentAnalytics.delay_days,
        "total_order_value": ShipmentAnalytics.total_order_value,
    }
    order_col = sort_map.get(sort_by, ShipmentAnalytics.purchase_ts)
    order_expr = (
        order_col.asc().nulls_last() if sort_dir == "asc" else order_col.desc().nulls_last()
    )

    count_stmt = select(func.count(ShipmentAnalytics.order_id))
    count_stmt = _apply_shipment_filters(
        count_stmt,
        start_date=start_date,
        end_date=end_date,
        category=category,
        state=state,
        status=status,
        delayed_only=delayed_only,
        search=search,
    )
    total = int(db.execute(count_stmt).scalar_one() or 0)

    data_stmt = (
        select(ShipmentAnalytics)
        .order_by(order_expr)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    data_stmt = _apply_shipment_filters(
        data_stmt,
        start_date=start_date,
        end_date=end_date,
        category=category,
        state=state,
        status=status,
        delayed_only=delayed_only,
        search=search,
    )
    objs = db.execute(data_stmt).scalars().all()
    items = [_serialize_shipment(o) for o in objs]
    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": math.ceil(total / page_size) if total > 0 else 0,
    }


def _serialize_shipment(o: ShipmentAnalytics) -> dict[str, Any]:
    return {
        "order_id": o.order_id,
        "customer_id": o.customer_id,
        "customer_state": o.customer_state,
        "primary_seller_state": o.primary_seller_state,
        "primary_category_en": o.primary_category_en,
        "order_status": o.order_status,
        "purchase_ts": o.purchase_ts,
        "delivered_customer_ts": o.delivered_customer_ts,
        "estimated_delivery_ts": o.estimated_delivery_ts,
        "delivery_days": float(o.delivery_days) if o.delivery_days is not None else None,
        "estimated_days": float(o.estimated_days) if o.estimated_days is not None else None,
        "delay_days": float(o.delay_days) if o.delay_days is not None else None,
        "is_delayed": o.is_delayed,
        "item_count": int(o.item_count),
        "total_order_value": float(o.total_order_value),
        "total_freight_value": float(o.total_freight_value),
        "avg_review_score": float(o.avg_review_score) if o.avg_review_score is not None else None,
    }


def get_shipment_detail(db: Session, order_id: str) -> dict[str, Any] | None:
    o = db.execute(
        select(ShipmentAnalytics).where(ShipmentAnalytics.order_id == order_id)
    ).scalar_one_or_none()
    if o is None:
        return None
    detail = _serialize_shipment(o)
    items = db.execute(select(OrderItem).where(OrderItem.order_id == order_id)).scalars().all()
    payments = (
        db.execute(select(OrderPayment).where(OrderPayment.order_id == order_id)).scalars().all()
    )
    detail["items"] = [
        {
            "order_item_id": it.order_item_id,
            "product_id": it.product_id,
            "seller_id": it.seller_id,
            "price": float(it.price),
            "freight_value": float(it.freight_value),
            "shipping_limit_ts": it.shipping_limit_ts.isoformat(),
        }
        for it in items
    ]
    detail["payments"] = [
        {
            "payment_sequential": p.payment_sequential,
            "payment_type": p.payment_type,
            "payment_installments": p.payment_installments,
            "payment_value": float(p.payment_value),
        }
        for p in payments
    ]
    return detail


def get_delivery_status_stats(db: Session) -> list[dict[str, Any]]:
    rows = db.execute(
        select(
            ShipmentAnalytics.order_status,
            func.count(ShipmentAnalytics.order_id).label("order_count"),
        )
        .group_by(ShipmentAnalytics.order_status)
        .order_by(func.count(ShipmentAnalytics.order_id).desc())
    ).all()
    total = sum(int(r.order_count) for r in rows) or 1
    return [
        {
            "order_status": r.order_status,
            "order_count": int(r.order_count),
            "percentage": round((int(r.order_count) / total) * 100.0, 2),
        }
        for r in rows
    ]


def get_state_delivery_stats(
    db: Session,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
) -> list[dict[str, Any]]:
    stmt = (
        select(
            ShipmentAnalytics.customer_state.label("state"),
            func.count(ShipmentAnalytics.order_id).label("total_orders"),
            func.count(case((ShipmentAnalytics.order_status == "delivered", 1))).label(
                "delivered_orders"
            ),
            func.count(case((ShipmentAnalytics.is_delayed.is_(True), 1))).label("delayed_orders"),
            func.count(case((ShipmentAnalytics.is_delayed.is_not(None), 1))).label("eval_orders"),
            func.avg(ShipmentAnalytics.delivery_days).label("avg_delivery_days"),
            func.avg(ShipmentAnalytics.estimated_days).label("avg_estimated_days"),
        )
        .group_by(ShipmentAnalytics.customer_state)
        .order_by(func.count(ShipmentAnalytics.order_id).desc())
    )
    stmt = _apply_shipment_filters(stmt, start_date=start_date, end_date=end_date)

    out = []
    for r in db.execute(stmt).mappings().all():
        ev = int(r["eval_orders"] or 0)
        delayed = int(r["delayed_orders"] or 0)
        out.append(
            {
                "state": r["state"],
                "total_orders": int(r["total_orders"]),
                "delivered_orders": int(r["delivered_orders"]),
                "delayed_orders": delayed,
                "delay_rate_pct": round((delayed / ev) * 100.0, 2) if ev > 0 else 0.0,
                "avg_delivery_days": round(float(r["avg_delivery_days"]), 2)
                if r["avg_delivery_days"] is not None
                else None,
                "avg_estimated_days": round(float(r["avg_estimated_days"]), 2)
                if r["avg_estimated_days"] is not None
                else None,
            }
        )
    return out


def get_delivery_time_buckets(db: Session) -> list[dict[str, Any]]:
    bucket_case = case(
        (ShipmentAnalytics.delivery_days < 5, "0-5 days"),
        (ShipmentAnalytics.delivery_days < 10, "5-10 days"),
        (ShipmentAnalytics.delivery_days < 15, "10-15 days"),
        (ShipmentAnalytics.delivery_days < 25, "15-25 days"),
        (ShipmentAnalytics.delivery_days < 40, "25-40 days"),
        else_="40+ days",
    )
    rows = db.execute(
        select(
            bucket_case.label("bucket"),
            func.count(ShipmentAnalytics.order_id).label("order_count"),
        )
        .where(ShipmentAnalytics.delivery_days.is_not(None))
        .group_by(bucket_case)
    ).all()
    order = ["0-5 days", "5-10 days", "10-15 days", "15-25 days", "25-40 days", "40+ days"]
    counts = {r.bucket: int(r.order_count) for r in rows}
    total = sum(counts.values()) or 1
    return [
        {
            "bucket": b,
            "order_count": counts.get(b, 0),
            "percentage": round((counts.get(b, 0) / total) * 100.0, 2),
        }
        for b in order
    ]


def list_sellers(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 25,
    state: str | None = None,
    min_orders: int = 1,
    sort_by: str = "reliability_score",
    sort_dir: str = "desc",
) -> dict[str, Any]:
    spd = SellerPerformanceDaily
    agg = (
        select(
            spd.seller_id,
            Seller.state.label("seller_state"),
            Seller.city.label("seller_city"),
            func.sum(spd.total_orders).label("total_orders"),
            func.sum(spd.delivered_orders).label("delivered_orders"),
            func.sum(spd.delayed_orders).label("delayed_orders"),
            func.sum(spd.cancelled_orders).label("cancelled_orders"),
            func.sum(spd.gross_sales).label("gross_sales"),
            func.avg(spd.avg_delivery_days).label("avg_delivery_days"),
            func.avg(spd.avg_review_score).label("avg_review_score"),
            func.avg(spd.reliability_score).label("reliability_score"),
        )
        .join(Seller, spd.seller_id == Seller.seller_id)
        .group_by(spd.seller_id, Seller.state, Seller.city)
        .having(func.sum(spd.total_orders) >= min_orders)
    )
    if state:
        agg = agg.where(Seller.state == state.upper().strip())

    subq = agg.subquery()
    sort_cols = {
        "reliability_score": subq.c.reliability_score,
        "total_orders": subq.c.total_orders,
        "gross_sales": subq.c.gross_sales,
        "delayed_orders": subq.c.delayed_orders,
        "avg_delivery_days": subq.c.avg_delivery_days,
    }
    sc = sort_cols.get(sort_by, subq.c.reliability_score)
    order_expr = sc.asc().nulls_last() if sort_dir == "asc" else sc.desc().nulls_last()

    # Single-pass window COUNT(*) avoids scanning seller_performance_daily twice per page load.
    rows = db.execute(
        select(subq, func.count().over().label("_total_count"))
        .order_by(order_expr)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).mappings().all()

    if rows:
        total = int(rows[0]["_total_count"] or 0)
    elif page > 1:
        total = int(db.execute(select(func.count()).select_from(subq)).scalar_one() or 0)
    else:
        total = 0

    items = []
    for r in rows:
        tot = int(r["total_orders"] or 0)
        deliv = int(r["delivered_orders"] or 0)
        delayed = int(r["delayed_orders"] or 0)
        items.append(
            {
                "seller_id": r["seller_id"],
                "seller_state": r["seller_state"],
                "seller_city": r["seller_city"],
                "total_orders": tot,
                "delivered_orders": deliv,
                "delayed_orders": delayed,
                "cancelled_orders": int(r["cancelled_orders"] or 0),
                "delivered_pct": round((deliv / tot) * 100.0, 2) if tot > 0 else 0.0,
                "delayed_pct": round((delayed / deliv) * 100.0, 2) if deliv > 0 else 0.0,
                "gross_sales": round(float(r["gross_sales"] or 0.0), 2),
                "avg_delivery_days": round(float(r["avg_delivery_days"]), 2)
                if r["avg_delivery_days"] is not None
                else None,
                "avg_review_score": round(float(r["avg_review_score"]), 2)
                if r["avg_review_score"] is not None
                else None,
                "reliability_score": round(float(r["reliability_score"]), 2)
                if r["reliability_score"] is not None
                else None,
                "insufficient_history": deliv < SELLER_MIN_HISTORY_ORDERS,
                "entity_type": "marketplace_seller",
            }
        )
    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": math.ceil(total / page_size) if total > 0 else 0,
    }


def get_seller_detail(db: Session, seller_id: str) -> dict[str, Any] | None:
    spd = SellerPerformanceDaily
    row = db.execute(
        select(
            spd.seller_id,
            Seller.state.label("seller_state"),
            Seller.city.label("seller_city"),
            func.sum(spd.total_orders).label("total_orders"),
            func.sum(spd.delivered_orders).label("delivered_orders"),
            func.sum(spd.delayed_orders).label("delayed_orders"),
            func.sum(spd.cancelled_orders).label("cancelled_orders"),
            func.sum(spd.gross_sales).label("gross_sales"),
            func.avg(spd.avg_delivery_days).label("avg_delivery_days"),
            func.avg(spd.avg_review_score).label("avg_review_score"),
            func.avg(spd.reliability_score).label("reliability_score"),
        )
        .join(Seller, spd.seller_id == Seller.seller_id)
        .where(spd.seller_id == seller_id)
        .group_by(spd.seller_id, Seller.state, Seller.city)
    ).mappings().first()
    if row is None:
        return None

    tot = int(row["total_orders"] or 0)
    deliv = int(row["delivered_orders"] or 0)
    delayed = int(row["delayed_orders"] or 0)
    month_expr = func.to_char(spd.metric_date, "YYYY-MM")
    trend_rows = db.execute(
        select(
            month_expr.label("month"),
            func.sum(spd.total_orders).label("total_orders"),
            func.sum(spd.delayed_orders).label("delayed_orders"),
            func.sum(spd.gross_sales).label("gross_sales"),
            func.avg(spd.reliability_score).label("reliability_score"),
        )
        .where(spd.seller_id == seller_id)
        .group_by(month_expr)
        .order_by(month_expr)
    ).mappings().all()

    return {
        "seller_id": row["seller_id"],
        "seller_state": row["seller_state"],
        "seller_city": row["seller_city"],
        "total_orders": tot,
        "delivered_orders": deliv,
        "delayed_orders": delayed,
        "cancelled_orders": int(row["cancelled_orders"] or 0),
        "delivered_pct": round((deliv / tot) * 100.0, 2) if tot > 0 else 0.0,
        "delayed_pct": round((delayed / deliv) * 100.0, 2) if deliv > 0 else 0.0,
        "gross_sales": round(float(row["gross_sales"] or 0.0), 2),
        "avg_delivery_days": round(float(row["avg_delivery_days"]), 2)
        if row["avg_delivery_days"] is not None
        else None,
        "avg_review_score": round(float(row["avg_review_score"]), 2)
        if row["avg_review_score"] is not None
        else None,
        "reliability_score": round(float(row["reliability_score"]), 2)
        if row["reliability_score"] is not None
        else None,
        "insufficient_history": deliv < SELLER_MIN_HISTORY_ORDERS,
        "entity_type": "marketplace_seller",
        "monthly_trend": [
            {
                "month": tr["month"],
                "total_orders": int(tr["total_orders"] or 0),
                "delayed_orders": int(tr["delayed_orders"] or 0),
                "gross_sales": round(float(tr["gross_sales"] or 0.0), 2),
                "reliability_score": round(float(tr["reliability_score"]), 2)
                if tr["reliability_score"] is not None
                else None,
            }
            for tr in trend_rows
        ],
    }


def get_seller_geo_stats(db: Session) -> list[dict[str, Any]]:
    cache_key = ("seller_geo_stats",)
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    spd = SellerPerformanceDaily
    rows = db.execute(
        select(
            Seller.state.label("state"),
            func.count(func.distinct(Seller.seller_id)).label("seller_count"),
            func.sum(spd.total_orders).label("total_orders"),
            func.sum(spd.delivered_orders).label("delivered_orders"),
            func.sum(spd.delayed_orders).label("delayed_orders"),
            func.avg(spd.avg_delivery_days).label("avg_delivery_days"),
            func.sum(spd.gross_sales).label("gross_sales"),
        )
        .join(Seller, spd.seller_id == Seller.seller_id)
        .group_by(Seller.state)
        .order_by(func.sum(spd.total_orders).desc())
    ).mappings().all()

    out = []
    for r in rows:
        deliv = int(r["delivered_orders"] or 0)
        delayed = int(r["delayed_orders"] or 0)
        out.append(
            {
                "state": r["state"],
                "seller_count": int(r["seller_count"] or 0),
                "total_orders": int(r["total_orders"] or 0),
                "delayed_orders": delayed,
                "delay_rate_pct": round((delayed / deliv) * 100.0, 2) if deliv > 0 else 0.0,
                "avg_delivery_days": round(float(r["avg_delivery_days"]), 2)
                if r["avg_delivery_days"] is not None
                else None,
                "gross_sales": round(float(r["gross_sales"] or 0.0), 2),
            }
        )
    return _cache_set(cache_key, out)
