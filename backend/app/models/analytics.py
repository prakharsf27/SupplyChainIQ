from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CHAR,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ShipmentAnalytics(Base):
    __tablename__ = "shipment_analytics"

    order_id: Mapped[str] = mapped_column(
        ForeignKey("orders.order_id", ondelete="CASCADE"), primary_key=True
    )
    customer_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    customer_state: Mapped[str] = mapped_column(CHAR(2), nullable=False, index=True)
    primary_seller_state: Mapped[str | None] = mapped_column(CHAR(2), nullable=True, index=True)
    primary_category_en: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    order_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    purchase_ts: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    delivered_customer_ts: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    estimated_delivery_ts: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    delivery_days: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    estimated_days: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    delay_days: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True, index=True)
    is_delayed: Mapped[bool | None] = mapped_column(Boolean, nullable=True, index=True)
    item_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_order_value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    total_freight_value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    avg_review_score: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)


class WeeklyCategoryDemand(Base):
    __tablename__ = "weekly_category_demand"

    week_start_date: Mapped[date] = mapped_column(Date, primary_key=True)
    category_name_en: Mapped[str] = mapped_column(String(120), primary_key=True)
    order_count: Mapped[int] = mapped_column(Integer, nullable=False)
    item_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    gross_revenue: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_freight: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    avg_item_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    __table_args__ = (
        Index("ix_weekly_category_demand_cat_week", "category_name_en", "week_start_date"),
    )


class SellerPerformanceDaily(Base):
    __tablename__ = "seller_performance_daily"

    seller_id: Mapped[str] = mapped_column(
        ForeignKey("sellers.seller_id", ondelete="CASCADE"), primary_key=True
    )
    metric_date: Mapped[date] = mapped_column(Date, primary_key=True)
    seller_state: Mapped[str] = mapped_column(CHAR(2), nullable=False, index=True)
    total_orders: Mapped[int] = mapped_column(Integer, nullable=False)
    delivered_orders: Mapped[int] = mapped_column(Integer, nullable=False)
    delayed_orders: Mapped[int] = mapped_column(Integer, nullable=False)
    cancelled_orders: Mapped[int] = mapped_column(Integer, nullable=False)
    gross_sales: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    avg_delivery_days: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    avg_review_score: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)
    reliability_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)

    __table_args__ = (Index("ix_seller_perf_date", "metric_date"),)
