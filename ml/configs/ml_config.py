"""Shared configuration constants for SupplyChainIQ ML pipelines."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
GOLD_DIR = PROJECT_ROOT / "data" / "gold"
ML_DIR = PROJECT_ROOT / "ml"
ARTIFACTS_DIR = ML_DIR / "artifacts"
DELIVERY_ARTIFACTS_DIR = ARTIFACTS_DIR / "delivery"
DEMAND_ARTIFACTS_DIR = ARTIFACTS_DIR / "demand"
ML_REPORTS_DIR = ML_DIR / "reports"

DELIVERY_DATASET_PATH = GOLD_DIR / "ml_features_delivery.parquet"
DEMAND_DATASET_PATH = GOLD_DIR / "ml_features_demand.parquet"

MLFLOW_TRACKING_URI = f"file://{PROJECT_ROOT / 'mlruns'}"
DELIVERY_EXPERIMENT_NAME = "supplychainiq_delivery_delay"
DEMAND_EXPERIMENT_NAME = "supplychainiq_demand_forecasting"

RANDOM_SEED = 42

# Chronological split fractions for delivery delay classification
DELIVERY_TRAIN_FRAC = 0.70
DELIVERY_VAL_FRAC = 0.15
# Test is remaining 0.15 chronologically

# Operational risk bucket thresholds (documented; updated dynamically from selected threshold)
DEFAULT_LOW_RISK_MAX = 0.30
DEFAULT_HIGH_RISK_MIN = 0.60

# Demand forecasting operational cutoff:
# Last two partial trailing weeks in Olist (2018-08-27: 132 items, 2018-09-03: 1 item)
# are truncated to prevent artificial drop artifacts in evaluation & recursive forecasting.
DEMAND_LAST_COMPLETE_WEEK = "2018-08-20"

# Weekly horizons corresponding to ~7, ~30, and ~90 days
FORECAST_HORIZONS_WEEKS = {
    "7d": 1,
    "30d": 4,
    "90d": 13,
}

# Strictly forbidden post-delivery columns for delivery delay prediction
FORBIDDEN_DELIVERY_FEATURES: frozenset[str] = frozenset(
    {
        "delivered_customer_ts",
        "delivered_carrier_ts",
        "order_delivered_customer_date",
        "order_delivered_carrier_date",
        "delivery_days",
        "delay_days",
        "review_score",
        "avg_review_score",
        "order_status",
        "is_delayed",
    }
)
