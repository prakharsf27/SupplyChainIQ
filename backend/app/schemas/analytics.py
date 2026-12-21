from datetime import date, datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    page: int
    page_size: int
    total: int
    total_pages: int


class DashboardSummary(BaseModel):
    total_orders: int
    delivered_orders: int
    delayed_orders: int
    on_time_orders: int
    cancelled_orders: int
    on_time_delivery_pct: float
    delayed_delivery_pct: float
    avg_delivery_days: float | None
    total_revenue: float
    avg_order_value: float
    active_sellers: int
    active_categories: int
    date_range: dict[str, str | None]


class DemandTrendPoint(BaseModel):
    period: str
    order_count: int
    item_quantity: int
    gross_revenue: float


class CategoryPerformanceItem(BaseModel):
    category_name_en: str
    order_count: int
    item_quantity: int
    gross_revenue: float
    delayed_orders: int
    delay_rate_pct: float


class StateDeliveryStat(BaseModel):
    state: str
    total_orders: int
    delivered_orders: int
    delayed_orders: int
    delay_rate_pct: float
    avg_delivery_days: float | None
    avg_estimated_days: float | None


class ShipmentItem(BaseModel):
    order_id: str
    customer_id: str
    customer_state: str
    primary_seller_state: str | None
    primary_category_en: str
    order_status: str
    purchase_ts: datetime
    delivered_customer_ts: datetime | None
    estimated_delivery_ts: datetime | None
    delivery_days: float | None
    estimated_days: float | None
    delay_days: float | None
    is_delayed: bool | None
    item_count: int
    total_order_value: float
    total_freight_value: float
    avg_review_score: float | None


class ShipmentDetail(ShipmentItem):
    items: list[dict] = Field(default_factory=list)
    payments: list[dict] = Field(default_factory=list)


class SellerRankingItem(BaseModel):
    seller_id: str
    seller_state: str
    seller_city: str
    total_orders: int
    delivered_orders: int
    delayed_orders: int
    cancelled_orders: int
    delivered_pct: float
    delayed_pct: float
    gross_sales: float
    avg_delivery_days: float | None
    avg_review_score: float | None
    reliability_score: float | None
    insufficient_history: bool
    entity_type: str = "marketplace_seller"


class SellerDetail(SellerRankingItem):
    monthly_trend: list[dict]


class SellerGeoStat(BaseModel):
    state: str
    seller_count: int
    total_orders: int
    delayed_orders: int
    delay_rate_pct: float
    avg_delivery_days: float | None
    gross_sales: float


class DeliveryStatusStat(BaseModel):
    order_status: str
    order_count: int
    percentage: float


class DeliveryTimeBucket(BaseModel):
    bucket: str
    order_count: int
    percentage: float


class ForecastPeriodPoint(BaseModel):
    category_name_en: str
    week_start_date: date
    horizon_step: int
    predicted_qty: float
    lower_80: float
    upper_80: float
    lower_95: float
    upper_95: float
