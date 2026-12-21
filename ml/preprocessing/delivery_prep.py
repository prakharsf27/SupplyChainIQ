"""Preprocessing, feature audit, and chronological splitting for delivery delay prediction."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ml.configs.ml_config import DELIVERY_TRAIN_FRAC, DELIVERY_VAL_FRAC
from ml.features.leakage_checks import (
    assert_chronological_split,
    assert_no_forbidden_delivery_columns,
)

TARGET_COL = "is_delayed"
ID_AND_TIME_COLS = ["order_id", "purchase_ts", "purchase_year"]

# Note: purchase_year is excluded deliberately because models cannot extrapolate future years.
RAW_NUMERIC_FEATURES = [
    "purchase_month",
    "purchase_quarter",
    "purchase_dayofweek",
    "purchase_hour",
    "purchase_is_weekend",
    "is_same_state",
    "haversine_distance_km",
    "item_count",
    "distinct_sellers",
    "distinct_products",
    "total_price",
    "total_freight_value",
    "freight_ratio",
    "total_weight_g",
    "total_volume_cm3",
    "avg_photos_qty",
    "payment_value_total",
    "max_installments",
    "estimated_days",
    "seller_prior_delivered_count",
    "seller_prior_delayed_count",
    "seller_prior_delay_rate",
]

ENGINEERED_FLAG_FEATURES = [
    "is_cold_start_seller",
    "is_geo_missing",
]

NUMERIC_FEATURES = RAW_NUMERIC_FEATURES + ENGINEERED_FLAG_FEATURES

CATEGORICAL_FEATURES = [
    "primary_category_en",
    "customer_state",
    "primary_seller_state",
    "primary_payment_type",
]

ALL_MODEL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES


@dataclass
class DeliverySplit:
    X_train: pd.DataFrame
    y_train: pd.Series
    X_val: pd.DataFrame
    y_val: pd.Series
    X_test: pd.DataFrame
    y_test: pd.Series
    train_ts: pd.Series
    val_ts: pd.Series
    test_ts: pd.Series
    test_order_ids: pd.Series


def add_delivery_domain_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create deterministic row-level missingness indicators with zero target/future info."""
    out = df.copy()
    # Cast pandas nullable Int64/Float64 to standard float64 so scikit-learn imputers handle NaNs cleanly.
    for col in RAW_NUMERIC_FEATURES:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce").astype("float64")
    for col in CATEGORICAL_FEATURES:
        if col in out.columns:
            out[col] = out[col].astype("object").where(out[col].notna(), np.nan)

    out["is_cold_start_seller"] = (out["seller_prior_delivered_count"].fillna(0) == 0).astype(
        "float64"
    )
    out["is_geo_missing"] = out["haversine_distance_km"].isna().astype("float64")
    return out


def prepare_delivery_features(df: pd.DataFrame) -> pd.DataFrame:
    """Select and prepare the exact allowlisted pre-delivery feature matrix."""
    assert_no_forbidden_delivery_columns(ALL_MODEL_FEATURES)
    enriched = add_delivery_domain_features(df)
    return enriched[ALL_MODEL_FEATURES].copy()


def chronological_delivery_split(
    df: pd.DataFrame,
    train_frac: float = DELIVERY_TRAIN_FRAC,
    val_frac: float = DELIVERY_VAL_FRAC,
) -> DeliverySplit:
    """Sort strictly by purchase_ts and split into chronological train / val / test partitions."""
    ordered = df.sort_values(["purchase_ts", "order_id"]).reset_index(drop=True)
    n = len(ordered)
    train_end = int(n * train_frac)
    val_end = int(n * (train_frac + val_frac))

    train_df = ordered.iloc[:train_end]
    val_df = ordered.iloc[train_end:val_end]
    test_df = ordered.iloc[val_end:]

    assert_chronological_split(
        train_df["purchase_ts"], val_df["purchase_ts"], test_df["purchase_ts"], label="delivery"
    )

    return DeliverySplit(
        X_train=prepare_delivery_features(train_df),
        y_train=train_df[TARGET_COL].astype(int).reset_index(drop=True),
        X_val=prepare_delivery_features(val_df),
        y_val=val_df[TARGET_COL].astype(int).reset_index(drop=True),
        X_test=prepare_delivery_features(test_df),
        y_test=test_df[TARGET_COL].astype(int).reset_index(drop=True),
        train_ts=train_df["purchase_ts"].reset_index(drop=True),
        val_ts=val_df["purchase_ts"].reset_index(drop=True),
        test_ts=test_df["purchase_ts"].reset_index(drop=True),
        test_order_ids=test_df["order_id"].reset_index(drop=True),
    )


def build_delivery_preprocessor(scale_numeric: bool = False) -> ColumnTransformer:
    """Build a leak-free train-only ColumnTransformer for delivery delay models."""
    num_steps: list[tuple[str, object]] = [("imputer", SimpleImputer(strategy="median"))]
    if scale_numeric:
        num_steps.append(("scaler", StandardScaler()))
    num_pipeline = Pipeline(steps=num_steps)

    cat_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="constant", fill_value="missing")),
            ("encoder", OneHotEncoder(handle_unknown="ignore", sparse_output=False, min_frequency=15)),
        ]
    )

    return ColumnTransformer(
        transformers=[
            ("num", num_pipeline, NUMERIC_FEATURES),
            ("cat", cat_pipeline, CATEGORICAL_FEATURES),
        ],
        remainder="drop",
        verbose_feature_names_out=True,
    )
