import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

HorizonLabel = Literal["7d", "30d", "90d"]


class ForecastGenerateRequest(BaseModel):
    horizon: HorizonLabel = "30d"
    categories: list[str] | None = Field(
        default=None, description="Optional list of English category names; omit for all 74"
    )
    persist: bool = True


class ForecastRow(BaseModel):
    category_name_en: str
    week_start_date: date
    horizon_step: int
    predicted_qty: float
    lower_80: float
    upper_80: float
    lower_95: float
    upper_95: float


class ForecastRunResponse(BaseModel):
    run_id: uuid.UUID | None
    model_name: str
    model_version: str
    granularity: str = "weekly_category"
    horizon_label: HorizonLabel
    horizon_weeks: int
    total_predicted_units: float
    total_lower_80: float
    total_upper_80: float
    category_totals: list[dict[str, Any]]
    weekly_series: list[ForecastRow]
    note: str = (
        "Forecasts are weekly category totals mapped to 7d=1w, 30d=4w, 90d=13w "
        "— not daily predictions."
    )


class ForecastRunSummary(BaseModel):
    id: uuid.UUID
    horizon_label: str
    horizon_weeks: int
    category_filter: str | None
    total_predicted_units: float
    created_at: datetime


class BacktestHorizonOption(BaseModel):
    value: Literal["7d", "30d", "90d"]
    label: str
    weeks: int


class BacktestCutoffOption(BaseModel):
    cutoff_date: str
    train_weeks: int
    max_eval_weeks: int
    supported_horizons: list[str]
    eval_end_date: str


class BacktestMetrics(BaseModel):
    n_observations: int
    n_zero_actuals: int
    total_actual: float
    total_predicted: float
    mae: float | None = None
    rmse: float | None = None
    wape: float | None = None
    mape: float | None = None
    mape_n_nonzero: int = 0
    mape_excluded_zeros: int = 0
    bias: float | None = None
    normalized_score: float | None = None
    coverage_80: float | None = None
    baseline_wape: float | None = None
    wape_improvement_vs_baseline: float | None = None


class BacktestPoint(BaseModel):
    week_start_date: str
    segment: Literal["train", "eval"]
    horizon_step: int | None = None
    actual: float
    predicted: float | None = None
    baseline_predicted: float | None = None
    lower_80: float | None = None
    upper_80: float | None = None
    error: float | None = None
    abs_error: float | None = None
    in_interval_80: bool | None = None


class BacktestOptionsResponse(BaseModel):
    categories: list[str]
    horizons: list[BacktestHorizonOption]
    cutoffs: list[BacktestCutoffOption]
    dataset_span: dict
    pooled_backtest_metrics: BacktestMetrics | None = None
    champion_reference: dict | None = None
    seasonality_note: str
    model_name: str
    baseline_name: str


class BacktestEvaluationResponse(BaseModel):
    cutoff_date: str
    horizon_label: str
    horizon_weeks: int
    eval_weeks: int
    category: str | None = None
    metric_scope: str
    model_name: str
    baseline_name: str
    dataset_span: dict
    metrics: BacktestMetrics
    aggregate_weekly_metrics: BacktestMetrics | None = None
    overall_model_metrics: dict | None = None
    series: list[BacktestPoint]
    seasonality_note: str


class DeliveryPredictionInput(BaseModel):
    """Strictly pre-delivery feature schema matching ml/artifacts/delivery/feature_schema.json."""

    model_config = ConfigDict(extra="forbid")

    order_id: str | None = Field(default=None, max_length=64)
    purchase_month: int = Field(ge=1, le=12)
    purchase_quarter: int = Field(ge=1, le=4)
    purchase_dayofweek: int = Field(ge=0, le=6)
    purchase_hour: int = Field(ge=0, le=23)
    purchase_is_weekend: int = Field(ge=0, le=1)
    primary_category_en: str = Field(min_length=1, max_length=120)
    customer_state: str = Field(min_length=2, max_length=2)
    primary_seller_state: str = Field(min_length=2, max_length=2)
    is_same_state: int = Field(ge=0, le=1)
    haversine_distance_km: float | None = Field(default=None, ge=0)
    item_count: int = Field(ge=1)
    distinct_sellers: int = Field(ge=1)
    distinct_products: int = Field(ge=1)
    total_price: float = Field(ge=0)
    total_freight_value: float = Field(ge=0)
    freight_ratio: float = Field(ge=0)
    total_weight_g: float | None = Field(default=None, ge=0)
    total_volume_cm3: float | None = Field(default=None, ge=0)
    avg_photos_qty: float | None = Field(default=None, ge=0)
    payment_value_total: float = Field(ge=0)
    max_installments: int = Field(ge=0)
    primary_payment_type: str = Field(min_length=1, max_length=32)
    estimated_days: float = Field(gt=0)
    seller_prior_delivered_count: int = Field(ge=0)
    seller_prior_delayed_count: int = Field(ge=0)
    seller_prior_delay_rate: float | None = Field(default=None, ge=0, le=1)
    include_shap: bool = True


class ShapFactor(BaseModel):
    feature: str
    shap_value: float
    direction: Literal["increases_delay_risk", "reduces_delay_risk"]


class DeliveryPredictionResponse(BaseModel):
    prediction_id: uuid.UUID | None
    order_id: str | None
    delay_probability: float
    risk_level: Literal["Low", "Medium", "High"]
    is_flagged_delayed: bool
    threshold_used: float
    model_name: str
    model_version: str
    shap_top_factors: list[ShapFactor] | None = None
    warning: str | None = (
        "Probabilities reflect class-weighted model scores trained with scale_pos_weight=10.065; "
        "interpret alongside operational risk bands."
    )


class BatchDeliveryPredictionRequest(BaseModel):
    orders: list[DeliveryPredictionInput] = Field(min_length=1, max_length=100)


class BatchDeliveryPredictionResponse(BaseModel):
    count: int
    model_name: str
    model_version: str
    predictions: list[DeliveryPredictionResponse]
